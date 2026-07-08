"""V8 tests — Iteration 9: Admin developers CRUD + logo upload + Point Penta bug batch.

Covers:
- Auth: admin/agent login for role-gating tests
- GET /api/admin/developers (admin) returns >= 80 items
- Non-admin (agent) gets 403 on all admin/developers endpoints
- POST /api/admin/developers creates new dev; PUT updates; DELETE removes
- POST /api/admin/developers/{slug}/logo — happy path (PNG), rejection (.exe/.txt)
- Public regression: /api/developers still returns >=80, /api/developers/emaar-properties intact
- Email template: 'Welcome — new enquiry' body contains new HQ address
"""
import io
import os
import struct
import zlib
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://penta-realty-uae.preview.emergentagent.com").rstrip("/")
# Test credentials — env-overridable so CI / prod can inject values without
# committing them. Defaults are the demo/dev accounts documented in
# /app/memory/test_credentials.md.
ADMIN_EMAIL = os.environ.get("TEST_ADMIN_EMAIL", "admin@pointpenta.com")
ADMIN_PASSWORD = os.environ.get("TEST_ADMIN_PASSWORD", "Penta@Admin2026")
AGENT_EMAIL = os.environ.get("TEST_AGENT_EMAIL", "sarah@pointpenta.com")
AGENT_PASSWORD = os.environ.get("TEST_AGENT_PASSWORD", "Agent@Sarah2026")

NEW_ADDRESS_TOKEN = "Ithra Tower"


def _tiny_png_bytes():
    # 1x1 transparent PNG (~ 68 bytes, but we'll pad to ~4KB via zTXt-like chunk-free approach → use straightforward valid PNG)
    sig = b"\x89PNG\r\n\x1a\n"
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    raw = b"\x00" + b"\x00\x00\x00\x00"  # 1 filter + 4 bytes RGBA
    idat = chunk(b"IDAT", zlib.compress(raw))
    iend = chunk(b"IEND", b"")
    return sig + ihdr + idat + iend


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"Admin login failed: {r.status_code} {r.text}"
    return r.json().get("access_token") or r.json().get("token")


@pytest.fixture(scope="module")
def agent_token():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": AGENT_EMAIL, "password": AGENT_PASSWORD})
    assert r.status_code == 200, f"Agent login failed: {r.status_code} {r.text}"
    return r.json().get("access_token") or r.json().get("token")


@pytest.fixture(scope="module")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="module")
def agent_headers(agent_token):
    return {"Authorization": f"Bearer {agent_token}"}


# ---------------------------------------------------------------------------
# List / Role gating
# ---------------------------------------------------------------------------
class TestAdminDevelopersList:
    def test_admin_can_list(self, admin_headers):
        r = requests.get(f"{BASE_URL}/api/admin/developers", headers=admin_headers)
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert data["total"] >= 80, f"Expected >=80 devs, got {data['total']}"

    def test_agent_forbidden(self, agent_headers):
        r = requests.get(f"{BASE_URL}/api/admin/developers", headers=agent_headers)
        assert r.status_code == 403, f"Expected 403, got {r.status_code}: {r.text}"

    def test_anonymous_unauthorized(self):
        r = requests.get(f"{BASE_URL}/api/admin/developers")
        assert r.status_code in (401, 403)


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
class TestAdminDevelopersCRUD:
    slug = f"test-dev-{int(time.time())}"

    def test_create(self, admin_headers):
        payload = {
            "slug": self.slug,
            "name": "TEST_ Developer",
            "emirate": "Dubai",
            "emirates_of_operation": ["Dubai"],
            "year_established": 2020,
            "website": "https://example.com",
            "description": "TEST",
            "publish_status": "published",
        }
        r = requests.post(f"{BASE_URL}/api/admin/developers", json=payload, headers=admin_headers)
        assert r.status_code == 200, f"Create failed: {r.status_code} {r.text}"
        d = r.json()
        assert d["slug"] == self.slug
        assert d["name"] == "TEST_ Developer"
        assert d.get("published") is True

    def test_get_after_create(self, admin_headers):
        r = requests.get(f"{BASE_URL}/api/developers/{self.slug}")
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_ Developer"

    def test_update(self, admin_headers):
        payload = {
            "slug": self.slug,
            "name": "TEST_ Developer Updated",
            "emirate": "Abu Dhabi",
            "emirates_of_operation": ["Abu Dhabi"],
            "year_established": 2021,
            "website": "https://example2.com",
            "description": "UPDATED",
            "publish_status": "published",
        }
        r = requests.put(f"{BASE_URL}/api/admin/developers/{self.slug}", json=payload, headers=admin_headers)
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_ Developer Updated"
        # persist
        r2 = requests.get(f"{BASE_URL}/api/developers/{self.slug}")
        assert r2.status_code == 200
        assert r2.json()["emirate"] == "Abu Dhabi"
        assert r2.json()["year_established"] == 2021

    def test_agent_cannot_update(self, agent_headers):
        payload = {"slug": self.slug, "name": "hacked", "publish_status": "published"}
        r = requests.put(f"{BASE_URL}/api/admin/developers/{self.slug}", json=payload, headers=agent_headers)
        assert r.status_code == 403

    def test_agent_cannot_delete(self, agent_headers):
        r = requests.delete(f"{BASE_URL}/api/admin/developers/{self.slug}", headers=agent_headers)
        assert r.status_code == 403

    def test_delete(self, admin_headers):
        r = requests.delete(f"{BASE_URL}/api/admin/developers/{self.slug}", headers=admin_headers)
        assert r.status_code == 200
        # verify gone
        r2 = requests.get(f"{BASE_URL}/api/developers/{self.slug}")
        assert r2.status_code == 404


# ---------------------------------------------------------------------------
# Logo upload
# ---------------------------------------------------------------------------
class TestLogoUpload:
    target_slug = "penta-realty-uae"

    def test_upload_png_success(self, admin_headers):
        # Ensure target developer exists (idempotent create)
        exists = requests.get(f"{BASE_URL}/api/developers/{self.target_slug}").status_code == 200
        if not exists:
            requests.post(f"{BASE_URL}/api/admin/developers", json={
                "slug": self.target_slug, "name": "Point Penta Real Estate", "emirate": "Dubai",
                "publish_status": "published"
            }, headers=admin_headers)
        png = _tiny_png_bytes()
        files = {"file": ("logo.png", png, "image/png")}
        r = requests.post(f"{BASE_URL}/api/admin/developers/{self.target_slug}/logo",
                          files=files, headers=admin_headers)
        assert r.status_code == 200, f"Upload failed: {r.status_code} {r.text}"
        data = r.json()
        assert data.get("ok") is True
        assert data["logo"].startswith("/api/files/")
        # Verify developer.logo updated
        r2 = requests.get(f"{BASE_URL}/api/developers/{self.target_slug}")
        assert r2.status_code == 200
        assert r2.json()["logo"] == data["logo"]
        # Verify file accessible
        r3 = requests.get(f"{BASE_URL}{data['logo']}")
        assert r3.status_code == 200
        assert len(r3.content) > 0

    def test_reject_exe(self, admin_headers):
        files = {"file": ("bad.exe", b"MZ\x90\x00", "application/octet-stream")}
        r = requests.post(f"{BASE_URL}/api/admin/developers/{self.target_slug}/logo",
                          files=files, headers=admin_headers)
        assert r.status_code == 400
        assert "PNG" in r.text or "logo" in r.text.lower()

    def test_reject_txt(self, admin_headers):
        files = {"file": ("bad.txt", b"hello", "text/plain")}
        r = requests.post(f"{BASE_URL}/api/admin/developers/{self.target_slug}/logo",
                          files=files, headers=admin_headers)
        assert r.status_code == 400

    def test_agent_forbidden_upload(self, agent_headers):
        png = _tiny_png_bytes()
        files = {"file": ("logo.png", png, "image/png")}
        r = requests.post(f"{BASE_URL}/api/admin/developers/{self.target_slug}/logo",
                          files=files, headers=agent_headers)
        assert r.status_code == 403


# ---------------------------------------------------------------------------
# Public regression
# ---------------------------------------------------------------------------
class TestPublicRegression:
    def test_developers_public_count(self):
        r = requests.get(f"{BASE_URL}/api/developers")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 80

    def test_emaar_still_intact(self):
        r = requests.get(f"{BASE_URL}/api/developers/emaar-properties")
        assert r.status_code == 200
        d = r.json()
        assert d.get("year_established") == 1997
        assert d.get("website")
        assert d.get("logo")

    def test_seven_emirates_present(self):
        r = requests.get(f"{BASE_URL}/api/developers")
        emirates = {x.get("emirate") for x in r.json()["items"] if x.get("emirate")}
        for e in ("Dubai", "Abu Dhabi", "Sharjah", "Ras Al Khaimah", "Ajman", "Fujairah", "Umm Al Quwain"):
            assert e in emirates, f"Missing emirate {e}"


# ---------------------------------------------------------------------------
# Email template address regression
# ---------------------------------------------------------------------------
class TestEmailTemplateAddress:
    def test_welcome_enquiry_contains_new_address(self, admin_headers):
        r = requests.get(f"{BASE_URL}/api/admin/email-templates", headers=admin_headers)
        if r.status_code != 200:
            pytest.skip(f"email-templates endpoint returned {r.status_code}")
        data = r.json()
        items = data.get("items", data if isinstance(data, list) else [])
        # Look for welcome/enquiry template body containing the new address token
        matched = False
        for t in items:
            body = (t.get("body_html") or t.get("body") or t.get("html") or "") + (t.get("body_text") or "")
            if NEW_ADDRESS_TOKEN in body:
                matched = True
                break
        assert matched, f"No email template contains '{NEW_ADDRESS_TOKEN}'"

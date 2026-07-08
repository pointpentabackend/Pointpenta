"""
V4 UAE data-module tests: Communities DB, Projects CRUD, Imports, Approvals, Map pins.
Read-mostly + one draft slug per test class to keep the DB clean.
"""
import io
import os
import uuid
import json
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://penta-realty-uae.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
# Test credentials — env-overridable so CI / prod can inject values without
# committing them. Defaults are the demo/dev accounts documented in
# /app/memory/test_credentials.md.
ADMIN_EMAIL = os.environ.get("TEST_ADMIN_EMAIL", "admin@pointpenta.com")
ADMIN_PASSWORD = os.environ.get("TEST_ADMIN_PASSWORD", "Penta@Admin2026")
AGENT_EMAIL = os.environ.get("TEST_AGENT_EMAIL", "sarah@pointpenta.com")
AGENT_PASSWORD = os.environ.get("TEST_AGENT_PASSWORD", "Agent@Sarah2026")


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="module")
def admin_token(s):
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"admin login failed: {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def agent_token(s):
    r = s.post(f"{API}/auth/login", json={"email": AGENT_EMAIL, "password": AGENT_PASSWORD})
    assert r.status_code == 200, f"agent login failed: {r.text}"
    return r.json()["token"]


def _h(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# -----------------------------------------------------------------------------
# Public Communities & Map
# -----------------------------------------------------------------------------
class TestPublicCommunities:
    def test_communities_returns_12(self, s):
        r = s.get(f"{API}/communities")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 12, f"expected >=12 communities, got {len(items)}"
        names = [c["name"] for c in items]
        assert "Downtown Dubai" in names

    def test_community_has_lat_lng_and_score(self, s):
        items = s.get(f"{API}/communities").json()["items"]
        for c in items:
            assert c.get("latitude") is not None, f"community {c['name']} missing lat"
            assert c.get("longitude") is not None, f"community {c['name']} missing lng"
            assert c.get("investment_score") is not None, f"community {c['name']} missing investment_score"


class TestMapPins:
    def test_map_pins_default(self, s):
        r = s.get(f"{API}/map/pins")
        assert r.status_code == 200
        d = r.json()
        assert "projects" in d and "listings" in d and "communities" in d
        # rough expected counts per spec: 12/20/11
        assert len(d["projects"]) >= 10, f"projects={len(d['projects'])}"
        assert len(d["listings"]) >= 18, f"listings={len(d['listings'])}"
        assert len(d["communities"]) >= 10, f"communities={len(d['communities'])}"
        # every pin has lat+lng
        for group in ("projects", "listings", "communities"):
            for p in d[group]:
                assert p.get("latitude") is not None, f"{group} pin missing lat: {p}"
                assert p.get("longitude") is not None, f"{group} pin missing lng: {p}"

    def test_map_pins_include_filter(self, s):
        r = s.get(f"{API}/map/pins", params={"include": "projects"})
        assert r.status_code == 200
        d = r.json()
        assert len(d["projects"]) > 0
        assert d["listings"] == []
        assert d["communities"] == []

    def test_map_pins_community_narrows(self, s):
        r = s.get(f"{API}/map/pins", params={"community": "Downtown Dubai"})
        assert r.status_code == 200
        d = r.json()
        # all pins that carry a community field should match
        for p in d["projects"]:
            assert (p.get("community") or "").lower() == "downtown dubai"


# -----------------------------------------------------------------------------
# Auth: admin-only guard
# -----------------------------------------------------------------------------
class TestAdminGuard:
    def test_non_admin_forbidden_projects(self, agent_token):
        r = requests.post(f"{API}/admin/projects",
                          json={"slug": "TEST_x", "name": "TEST_x"},
                          headers=_h(agent_token))
        assert r.status_code == 403

    def test_non_admin_forbidden_drafts(self, agent_token):
        r = requests.get(f"{API}/admin/drafts", headers=_h(agent_token))
        assert r.status_code == 403

    def test_no_auth_forbidden(self, s):
        r = s.get(f"{API}/admin/drafts")
        # FastAPI HTTPBearer returns 403 by default when Authorization header missing
        assert r.status_code in (401, 403)


# -----------------------------------------------------------------------------
# Admin: Projects CRUD (create → update → delete lifecycle)
# -----------------------------------------------------------------------------
class TestAdminProjectsCRUD:
    SLUG = f"test-v4-project-{uuid.uuid4().hex[:6]}"

    def test_create_project(self, admin_token):
        payload = {
            "slug": self.SLUG,
            "name": "TEST V4 Project",
            "community": "Downtown Dubai",
            "status": "off-plan",
            "starting_price": 2500000,
            "latitude": 25.1972,
            "longitude": 55.2744,
            "unit_types": ["1BR", "2BR"],
            "amenities": ["pool", "gym"],
            "publish_status": "draft",
        }
        r = requests.post(f"{API}/admin/projects", json=payload, headers=_h(admin_token))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["slug"] == self.SLUG
        assert d["publish_status"] == "draft"
        assert d["published"] is False

    def test_duplicate_slug_rejected(self, admin_token):
        r = requests.post(f"{API}/admin/projects",
                          json={"slug": self.SLUG, "name": "dup"},
                          headers=_h(admin_token))
        assert r.status_code == 400

    def test_update_project(self, admin_token):
        r = requests.put(f"{API}/admin/projects/{self.SLUG}",
                         json={"slug": self.SLUG, "name": "TEST V4 Project Updated",
                               "starting_price": 3000000, "publish_status": "draft"},
                         headers=_h(admin_token))
        assert r.status_code == 200, r.text
        assert r.json()["name"] == "TEST V4 Project Updated"

    def test_appears_in_admin_list(self, admin_token):
        r = requests.get(f"{API}/admin/projects", params={"publish_status": "draft"},
                         headers=_h(admin_token))
        assert r.status_code == 200
        slugs = [p["slug"] for p in r.json()["items"]]
        assert self.SLUG in slugs

    def test_delete_project(self, admin_token):
        r = requests.delete(f"{API}/admin/projects/{self.SLUG}", headers=_h(admin_token))
        assert r.status_code == 200


# -----------------------------------------------------------------------------
# Admin: Communities CRUD
# -----------------------------------------------------------------------------
class TestAdminCommunitiesCRUD:
    SLUG = f"test-v4-community-{uuid.uuid4().hex[:6]}"

    def test_create_community(self, admin_token):
        payload = {
            "slug": self.SLUG,
            "name": "TEST V4 Community",
            "emirate": "Dubai",
            "city": "Dubai",
            "latitude": 25.1,
            "longitude": 55.2,
            "investment_score": 7.5,
            "schools": ["Test School"],
            "publish_status": "draft",
        }
        r = requests.post(f"{API}/admin/communities", json=payload, headers=_h(admin_token))
        assert r.status_code == 200, r.text
        assert r.json()["slug"] == self.SLUG

    def test_update_community(self, admin_token):
        r = requests.put(f"{API}/admin/communities/{self.SLUG}",
                         json={"slug": self.SLUG, "name": "TEST V4 Community Updated",
                               "publish_status": "draft"},
                         headers=_h(admin_token))
        assert r.status_code == 200, r.text
        assert r.json()["name"] == "TEST V4 Community Updated"

    def test_delete_community(self, admin_token):
        r = requests.delete(f"{API}/admin/communities/{self.SLUG}", headers=_h(admin_token))
        assert r.status_code == 200


# -----------------------------------------------------------------------------
# Data imports
# -----------------------------------------------------------------------------
class TestImports:
    csv_slug = f"test-csv-{uuid.uuid4().hex[:6]}"
    excel_slug = f"test-xls-{uuid.uuid4().hex[:6]}"
    json_slug = f"test-json-{uuid.uuid4().hex[:6]}"
    xml_slug = f"test-xml-{uuid.uuid4().hex[:6]}"

    def test_csv_import(self, admin_token):
        csv = f"name,community,starting_price\nTEST CSV Row {self.csv_slug},Downtown Dubai,1500000\n"
        files = {"file": (f"import-{self.csv_slug}.csv", io.BytesIO(csv.encode()), "text/csv")}
        r = requests.post(f"{API}/admin/import/csv",
                          params={"entity": "project"},
                          files=files,
                          headers={"Authorization": f"Bearer {admin_token}"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["created"] >= 1
        assert "errors" in d and "skipped" in d

    def test_json_import(self, admin_token):
        payload = {
            "entity": "project",
            "rows": [{"name": f"TEST JSON Project {self.json_slug}", "community": "Dubai Marina"}],
        }
        r = requests.post(f"{API}/admin/import/json", json=payload, headers=_h(admin_token))
        assert r.status_code == 200, r.text
        assert r.json()["created"] >= 1

    def test_xml_import(self, admin_token):
        xml = (
            f"<root><item><name>TEST XML Project {self.xml_slug}</name>"
            f"<community>Business Bay</community></item></root>"
        )
        r = requests.post(f"{API}/admin/import/xml",
                          json={"entity": "project", "xml": xml, "record_tag": "item"},
                          headers=_h(admin_token))
        assert r.status_code == 200, r.text
        assert r.json()["created"] >= 1

    def test_alnair_placeholder_501(self, admin_token):
        r = requests.post(f"{API}/admin/import/alnair", headers=_h(admin_token))
        assert r.status_code == 501, r.text
        body = r.json()
        # FastAPI wraps HTTPException in {"detail": ...}
        detail = body.get("detail", body)
        assert detail.get("status") == "not_connected"


# -----------------------------------------------------------------------------
# Approvals workflow
# -----------------------------------------------------------------------------
class TestApprovals:
    SLUG = f"test-approval-{uuid.uuid4().hex[:6]}"
    project_id = None

    def test_create_draft_project(self, admin_token):
        payload = {"slug": self.SLUG, "name": "TEST Approval Project", "publish_status": "draft"}
        r = requests.post(f"{API}/admin/projects", json=payload, headers=_h(admin_token))
        assert r.status_code == 200, r.text
        TestApprovals.project_id = r.json()["id"]

    def test_drafts_contains_it(self, admin_token):
        r = requests.get(f"{API}/admin/drafts", headers=_h(admin_token))
        assert r.status_code == 200
        d = r.json()
        assert "projects" in d and "communities" in d
        ids = [p["id"] for p in d["projects"]]
        assert TestApprovals.project_id in ids

    def test_publish_flips_status(self, admin_token):
        r = requests.post(
            f"{API}/admin/approve/project/{TestApprovals.project_id}",
            params={"action": "publish"},
            headers=_h(admin_token),
        )
        assert r.status_code == 200, r.text
        assert r.json()["publish_status"] == "published"

    def test_reject_flips_back(self, admin_token):
        r = requests.post(
            f"{API}/admin/approve/project/{TestApprovals.project_id}",
            params={"action": "reject"},
            headers=_h(admin_token),
        )
        assert r.status_code == 200
        assert r.json()["publish_status"] == "draft"

    def test_cleanup(self, admin_token):
        requests.delete(f"{API}/admin/projects/{self.SLUG}", headers=_h(admin_token))

"""
Comprehensive backend API tests for Point Penta Real Estate.
Covers: health, listings, single listing, areas, journal, agents, stats,
auth (admin/agent/wrong), leads, admin listings/leads CRUD & workflow,
calculators, AI (describe, chat SSE), object storage upload, admin/agents.
"""
import io
import os
import time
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


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------
@pytest.fixture(scope="session")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="session")
def admin_token(s):
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session")
def agent_token(s):
    r = s.post(f"{API}/auth/login", json={"email": AGENT_EMAIL, "password": AGENT_PASSWORD})
    assert r.status_code == 200, f"agent login failed: {r.status_code} {r.text}"
    return r.json()["token"]


def _h(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ------------------------------------------------------------------
# Health
# ------------------------------------------------------------------
class TestHealth:
    def test_root(self, s):
        r = s.get(f"{API}/")
        assert r.status_code == 200
        j = r.json()
        assert j.get("ok") is True
        assert "Point Penta" in j.get("service", "")


# ------------------------------------------------------------------
# Public listings
# ------------------------------------------------------------------
class TestPublicListings:
    def test_list_seeded(self, s):
        r = s.get(f"{API}/listings")
        assert r.status_code == 200
        j = r.json()
        assert "items" in j and "total" in j
        assert j["total"] >= 8, f"expected at least 8 seeded listings, got {j['total']}"
        assert len(j["items"]) >= 8

    def test_filter_listing_type_buy(self, s):
        r = s.get(f"{API}/listings", params={"listing_type": "buy"})
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert item["listing_type"] == "buy"

    def test_filter_listing_type_rent(self, s):
        r = s.get(f"{API}/listings", params={"listing_type": "rent"})
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert item["listing_type"] == "rent"

    def test_filter_off_plan(self, s):
        r = s.get(f"{API}/listings", params={"listing_type": "off-plan"})
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert item["listing_type"] == "off-plan"

    def test_filter_commercial(self, s):
        r = s.get(f"{API}/listings", params={"listing_type": "commercial"})
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert item["listing_type"] == "commercial"

    def test_filter_bedrooms_and_price(self, s):
        r = s.get(f"{API}/listings", params={"bedrooms_min": 2, "price_max": 50000000})
        assert r.status_code == 200
        for item in r.json()["items"]:
            assert item["bedrooms"] >= 2
            assert item["price"] <= 50000000

    def test_filter_community(self, s):
        # Get one community from list
        j = s.get(f"{API}/listings").json()
        community = j["items"][0]["community"]
        r = s.get(f"{API}/listings", params={"community": community})
        assert r.status_code == 200
        assert len(r.json()["items"]) >= 1

    def test_single_listing(self, s):
        j = s.get(f"{API}/listings").json()
        lid = j["items"][0]["id"]
        r = s.get(f"{API}/listings/{lid}")
        assert r.status_code == 200
        d = r.json()
        assert d["id"] == lid
        assert "title" in d and "price" in d
        assert "images" in d
        assert "amenities" in d
        assert "features" in d

    def test_single_not_found(self, s):
        r = s.get(f"{API}/listings/nonexistent-id")
        assert r.status_code == 404


# ------------------------------------------------------------------
# Areas
# ------------------------------------------------------------------
class TestAreas:
    def test_list_areas(self, s):
        r = s.get(f"{API}/areas")
        assert r.status_code == 200
        j = r.json()
        assert len(j["items"]) >= 6, f"expected 6 seeded areas, got {len(j['items'])}"

    @pytest.mark.parametrize("slug", [
        "downtown-dubai", "palm-jumeirah", "dubai-marina",
        "business-bay", "difc", "mbr-city",
    ])
    def test_area_detail(self, s, slug):
        r = s.get(f"{API}/areas/{slug}")
        assert r.status_code == 200, f"missing area {slug}"
        d = r.json()
        assert d["slug"] == slug
        assert "name" in d and "intro" in d


# ------------------------------------------------------------------
# Journal
# ------------------------------------------------------------------
class TestJournal:
    def test_list(self, s):
        r = s.get(f"{API}/journal")
        assert r.status_code == 200
        j = r.json()
        assert len(j["items"]) >= 3

    def test_detail(self, s):
        j = s.get(f"{API}/journal").json()
        slug = j["items"][0]["slug"]
        r = s.get(f"{API}/journal/{slug}")
        assert r.status_code == 200
        assert r.json()["slug"] == slug


# ------------------------------------------------------------------
# Agents / Team
# ------------------------------------------------------------------
class TestAgents:
    def test_list_agents(self, s):
        r = s.get(f"{API}/agents")
        assert r.status_code == 200
        items = r.json()["items"]
        # Admin + at least 1 agent
        emails = [i.get("email") for i in items]
        assert ADMIN_EMAIL in emails
        assert AGENT_EMAIL in emails


# ------------------------------------------------------------------
# Public stats
# ------------------------------------------------------------------
class TestStats:
    def test_public(self, s):
        r = s.get(f"{API}/stats/public")
        assert r.status_code == 200
        d = r.json()
        assert d["listings"] >= 8
        assert d["communities"] >= 1
        assert d["agents"] >= 1
        assert d["years"] == 12


# ------------------------------------------------------------------
# Auth
# ------------------------------------------------------------------
class TestAuth:
    def test_admin_login(self, s):
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200
        d = r.json()
        assert "token" in d
        assert d["user"]["email"] == ADMIN_EMAIL
        assert d["user"]["role"] == "admin"
        assert "password_hash" not in d["user"]

    def test_agent_login(self, s):
        r = s.post(f"{API}/auth/login", json={"email": AGENT_EMAIL, "password": AGENT_PASSWORD})
        assert r.status_code == 200
        d = r.json()
        assert d["user"]["role"] == "agent"

    def test_wrong_credentials(self, s):
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
        assert r.status_code == 401

    def test_me(self, s, admin_token):
        r = requests.get(f"{API}/auth/me", headers=_h(admin_token))
        assert r.status_code == 200
        assert r.json()["email"] == ADMIN_EMAIL

    def test_me_no_auth(self, s):
        r = requests.get(f"{API}/auth/me")
        assert r.status_code == 401

    def test_logout(self, s):
        r = requests.post(f"{API}/auth/logout")
        assert r.status_code == 200


# ------------------------------------------------------------------
# Leads
# ------------------------------------------------------------------
class TestLeads:
    def test_public_lead_create(self, s):
        listings = s.get(f"{API}/listings").json()["items"]
        lid = listings[0]["id"]
        payload = {
            "name": "TEST_Test Buyer",
            "email": f"TEST_buyer_{uuid.uuid4().hex[:6]}@example.com",
            "phone": "+971501234567",
            "message": "Interested in this property",
            "listing_id": lid,
        }
        r = s.post(f"{API}/leads", json=payload)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["stage"] == "new"
        assert d["email"] == payload["email"]
        assert d.get("listing_id") == lid

    def test_admin_leads_list(self, admin_token):
        r = requests.get(f"{API}/admin/leads", headers=_h(admin_token))
        assert r.status_code == 200
        assert "items" in r.json()

    def test_lead_stage_update(self, s, admin_token):
        # create then move
        payload = {
            "name": "TEST_Kanban Buyer",
            "email": f"TEST_k_{uuid.uuid4().hex[:6]}@example.com",
            "phone": "+971501111111",
        }
        r = s.post(f"{API}/leads", json=payload)
        lead_id = r.json()["id"]
        r2 = requests.put(f"{API}/admin/leads/{lead_id}", json={"stage": "qualified"}, headers=_h(admin_token))
        assert r2.status_code == 200
        assert r2.json()["stage"] == "qualified"


# ------------------------------------------------------------------
# Admin listings CRUD & workflow
# ------------------------------------------------------------------
def _sample_listing():
    return {
        "title": "TEST_Test Listing",
        "description": "A great property for testing.",
        "listing_type": "buy",
        "property_type": "apartment",
        "price": 3500000,
        "bedrooms": 2,
        "bathrooms": 2,
        "area_sqft": 1200,
        "community": "Downtown Dubai",
        "images": ["https://example.com/a.jpg"],
        "amenities": ["pool", "gym"],
        "features": ["balcony"],
        "developer": "Emaar",
    }


class TestAdminListings:
    _admin_created_id = None
    _agent_created_id = None

    def test_admin_list(self, admin_token):
        r = requests.get(f"{API}/admin/listings", headers=_h(admin_token))
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 8

    def test_agent_sees_only_own(self, agent_token):
        r = requests.get(f"{API}/admin/listings", headers=_h(agent_token))
        assert r.status_code == 200
        # Seeded listings are assigned to the agent, so should have items
        items = r.json()["items"]
        # All should have same agent_id
        agent_me = requests.get(f"{API}/auth/me", headers=_h(agent_token)).json()
        for it in items:
            assert it.get("agent_id") == agent_me["id"]

    def test_admin_creates_published(self, admin_token):
        r = requests.post(f"{API}/listings", json=_sample_listing(), headers=_h(admin_token))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "published"
        TestAdminListings._admin_created_id = d["id"]

    def test_agent_creates_pending(self, agent_token):
        payload = _sample_listing()
        payload["title"] = "TEST_Agent Listing"
        r = requests.post(f"{API}/listings", json=payload, headers=_h(agent_token))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "pending"
        TestAdminListings._agent_created_id = d["id"]

    def test_agent_cannot_edit_others(self, agent_token):
        lid = TestAdminListings._admin_created_id
        assert lid
        payload = _sample_listing()
        payload["title"] = "TEST_Hijack"
        r = requests.put(f"{API}/listings/{lid}", json=payload, headers=_h(agent_token))
        assert r.status_code == 403

    def test_admin_updates(self, admin_token):
        lid = TestAdminListings._admin_created_id
        payload = _sample_listing()
        payload["title"] = "TEST_Updated"
        r = requests.put(f"{API}/listings/{lid}", json=payload, headers=_h(admin_token))
        assert r.status_code == 200
        assert r.json()["title"] == "TEST_Updated"

    def test_publish_agent_listing(self, admin_token):
        lid = TestAdminListings._agent_created_id
        r = requests.post(f"{API}/listings/{lid}/publish", headers=_h(admin_token))
        assert r.status_code == 200
        chk = requests.get(f"{API}/listings/{lid}").json()
        assert chk["status"] == "published"

    def test_archive(self, admin_token):
        lid = TestAdminListings._agent_created_id
        r = requests.post(f"{API}/listings/{lid}/archive", headers=_h(admin_token))
        assert r.status_code == 200

    def test_agent_cannot_publish(self, agent_token):
        # agent create then try publish
        payload = _sample_listing()
        payload["title"] = "TEST_Agent Cannot Publish"
        c = requests.post(f"{API}/listings", json=payload, headers=_h(agent_token)).json()
        r = requests.post(f"{API}/listings/{c['id']}/publish", headers=_h(agent_token))
        assert r.status_code == 403

    def test_admin_delete(self, admin_token):
        lid = TestAdminListings._admin_created_id
        r = requests.delete(f"{API}/listings/{lid}", headers=_h(admin_token))
        assert r.status_code == 200
        chk = requests.get(f"{API}/listings/{lid}")
        assert chk.status_code == 404


# ------------------------------------------------------------------
# Calculators
# ------------------------------------------------------------------
class TestCalculators:
    def test_mortgage(self, s):
        r = s.post(f"{API}/calc/mortgage", json={
            "price": 3000000, "down_payment_percent": 20,
            "interest_rate": 4.5, "years": 25,
        })
        assert r.status_code == 200
        d = r.json()
        assert d["principal"] == 2400000
        assert d["down_payment"] == 600000
        assert d["monthly_payment"] > 0
        assert d["total_paid"] > d["principal"]

    def test_dld(self, s):
        r = s.post(f"{API}/calc/dld", json={"price": 3000000, "agency_percent": 2})
        assert r.status_code == 200
        d = r.json()
        assert d["dld_transfer_fee"] == 120000  # 4%
        assert d["agency_fee"] == 60000  # 2%
        assert d["total_upfront_fees"] > 0

    def test_roi(self, s):
        r = s.post(f"{API}/calc/roi", json={
            "price": 2000000, "annual_rent": 150000, "service_charges": 15000,
        })
        assert r.status_code == 200
        d = r.json()
        assert d["gross_yield_percent"] == 7.5
        assert d["net_yield_percent"] == 6.75
        assert d["net_annual_income"] == 135000

    def test_golden_visa(self, s):
        d1 = s.post(f"{API}/calc/golden-visa", json={"property_value": 800000}).json()
        assert d1["eligible_2_year"] is True
        assert d1["eligible_10_year"] is False
        d2 = s.post(f"{API}/calc/golden-visa", json={"property_value": 2500000}).json()
        assert d2["eligible_10_year"] is True


# ------------------------------------------------------------------
# AI endpoints
# ------------------------------------------------------------------
class TestAI:
    def test_describe_requires_auth(self):
        r = requests.post(f"{API}/ai/describe-listing", json={"listing": {"title": "X"}})
        assert r.status_code == 401

    def test_describe_listing(self, admin_token):
        payload = {"listing": {
            "title": "Palm Villa", "community": "Palm Jumeirah",
            "bedrooms": 5, "price": 45000000, "view": "Sea view",
            "features": ["private beach"], "amenities": ["pool", "gym"],
        }}
        r = requests.post(f"{API}/ai/describe-listing", json=payload, headers=_h(admin_token), timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "description" in d
        assert isinstance(d["description"], str)
        assert len(d["description"]) > 40

    def test_ai_chat_stream(self):
        payload = {"session_id": f"test-{uuid.uuid4()}", "message": "Hello, tell me one thing about Dubai property."}
        with requests.post(f"{API}/ai/chat", json=payload, stream=True, timeout=90) as r:
            assert r.status_code == 200
            assert "text/event-stream" in r.headers.get("content-type", "")
            chunks = []
            done_seen = False
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if line.startswith("data:"):
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        done_seen = True
                        break
                    chunks.append(payload)
            assert done_seen, "SSE never terminated with [DONE]"
            assert len(chunks) > 0, "no content chunks streamed"


# ------------------------------------------------------------------
# Upload
# ------------------------------------------------------------------
class TestUpload:
    def test_requires_auth(self):
        files = {"file": ("x.png", io.BytesIO(b"fake"), "image/png")}
        r = requests.post(f"{API}/upload", files=files)
        assert r.status_code == 401

    def test_upload_success(self, admin_token):
        # 1x1 PNG
        png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
            b"\x00\x00\x00\x03\x00\x01\xd3\x8a\xb2\x08\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        files = {"file": ("test.png", io.BytesIO(png), "image/png")}
        r = requests.post(
            f"{API}/upload",
            files=files,
            headers={"Authorization": f"Bearer {admin_token}"},
            timeout=60,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert "path" in d and "url" in d
        assert d["url"].startswith("/api/files/")


# ------------------------------------------------------------------
# Admin agents
# ------------------------------------------------------------------
class TestAdminAgents:
    def test_agent_cannot_create_agent(self, agent_token):
        r = requests.post(f"{API}/admin/agents", json={
            "email": f"TEST_a_{uuid.uuid4().hex[:6]}@x.com",
            "password": "pw123456",
            "name": "TEST Nope",
        }, headers=_h(agent_token))
        assert r.status_code == 403

    def test_admin_creates_agent(self, admin_token):
        email = f"test_a_{uuid.uuid4().hex[:6]}@x.com"
        r = requests.post(f"{API}/admin/agents", json={
            "email": email,
            "password": "pw123456",
            "name": "TEST Agent",
            "phone": "+971500000000",
        }, headers=_h(admin_token))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["role"] == "agent"
        # backend lowercases emails
        assert d["email"] == email.lower()
        assert "password_hash" not in d

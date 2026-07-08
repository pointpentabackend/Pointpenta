"""
Point Penta v3 tests — Developers, Projects, Testimonials, FAQs
plus refined seed listings (20 UAE listings across 12 communities)
and expanded agent roster (Sarah + 5 seeded extras).
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
API = f"{BASE_URL}/api"

EXPECTED_COMMUNITIES = {
    "Downtown Dubai", "Palm Jumeirah", "Dubai Marina", "Business Bay",
    "MBR City", "DIFC", "Bluewaters Island", "Dubai Creek Harbour",
    "Damac Hills", "JVC", "Yas Island", "Arabian Ranches",
}

EXPECTED_FAQ_CATEGORIES = {
    "Buying", "Golden Visa", "Mortgages", "Taxes",
    "Off-plan", "Renting", "Point Penta",
}

SEEDED_AGENT_EMAILS = {
    "sarah@pointpenta.com",
    "raj@pointpenta.com",
    "olga@pointpenta.com",
    "hana@pointpenta.com",
    "michael@pointpenta.com",
    "wei@pointpenta.com",
}


# ------------------------------------------------------------------
# Developers
# ------------------------------------------------------------------
class TestDevelopers:
    def test_list_returns_8(self):
        r = requests.get(f"{API}/developers")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 8, f"expected 8 developers, got {len(items)}"
        # Required fields present
        for d in items:
            for k in ("slug", "name", "bio", "hero_image", "featured_communities"):
                assert k in d, f"developer missing field {k}: {d.get('slug')}"
            assert isinstance(d["featured_communities"], list)

    def test_emaar_detail(self):
        r = requests.get(f"{API}/developers/emaar")
        assert r.status_code == 200
        d = r.json()
        assert d["slug"] == "emaar"
        assert d["name"] == "Emaar Properties"
        assert "bio" in d and len(d["bio"]) > 20
        assert "projects" in d and isinstance(d["projects"], list)
        assert len(d["projects"]) >= 2, f"emaar should have >=2 projects, got {len(d['projects'])}"
        assert "listings" in d and isinstance(d["listings"], list)
        assert len(d["listings"]) >= 1, "emaar should have >=1 listing"

    def test_unknown_developer_404(self):
        r = requests.get(f"{API}/developers/no-such-slug-xyz")
        assert r.status_code == 404


# ------------------------------------------------------------------
# Projects
# ------------------------------------------------------------------
class TestProjects:
    def test_list_returns_12(self):
        r = requests.get(f"{API}/projects")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 12, f"expected 12 projects, got {len(items)}"
        for p in items:
            for k in ("slug", "name", "developer_id", "status", "community"):
                assert k in p

    def test_filter_off_plan(self):
        r = requests.get(f"{API}/projects", params={"status": "off-plan"})
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 5, f"expected >=5 off-plan projects, got {len(items)}"
        for p in items:
            assert p["status"] == "off-plan"

    def test_filter_completed(self):
        r = requests.get(f"{API}/projects", params={"status": "completed"})
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 1
        for p in items:
            assert p["status"] == "completed"

    def test_six_senses_detail(self):
        r = requests.get(f"{API}/projects/six-senses-the-palm")
        assert r.status_code == 200
        d = r.json()
        assert d["slug"] == "six-senses-the-palm"
        assert "developer" in d and isinstance(d["developer"], dict)
        assert d["developer"]["name"] == "Select Group", \
            f"expected Select Group, got {d['developer'].get('name')}"
        assert "listings" in d and isinstance(d["listings"], list)

    def test_unknown_project_404(self):
        r = requests.get(f"{API}/projects/no-such-project-xyz")
        assert r.status_code == 404


# ------------------------------------------------------------------
# Testimonials
# ------------------------------------------------------------------
class TestTestimonials:
    def test_returns_6(self):
        r = requests.get(f"{API}/testimonials")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 6, f"expected 6 testimonials, got {len(items)}"
        for t in items:
            for k in ("quote", "author_name", "author_role", "rating"):
                assert k in t, f"testimonial missing {k}"
            assert isinstance(t["rating"], (int, float))
            assert 1 <= t["rating"] <= 5


# ------------------------------------------------------------------
# FAQs
# ------------------------------------------------------------------
class TestFAQs:
    def test_returns_10_grouped(self):
        r = requests.get(f"{API}/faqs")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 10, f"expected 10 faqs, got {len(items)}"
        cats = set(f["category"] for f in items)
        missing = EXPECTED_FAQ_CATEGORIES - cats
        assert not missing, f"missing categories: {missing}"

    def test_category_filter(self):
        r = requests.get(f"{API}/faqs", params={"category": "Golden Visa"})
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 1
        for f in items:
            assert f["category"] == "Golden Visa"


# ------------------------------------------------------------------
# Listings — 20 seeded + community coverage + enrichment
# ------------------------------------------------------------------
class TestListingsSeed:
    def test_total_20_published(self):
        r = requests.get(f"{API}/listings", params={"limit": 50})
        assert r.status_code == 200
        d = r.json()
        assert d["total"] == 20, f"expected exactly 20 listings, got {d['total']}"
        assert len(d["items"]) == 20

    def test_community_coverage(self):
        r = requests.get(f"{API}/listings", params={"limit": 50})
        items = r.json()["items"]
        comms = set(it["community"] for it in items)
        missing = EXPECTED_COMMUNITIES - comms
        assert not missing, f"missing communities: {missing}"

    def test_burj_vista_enrichment(self):
        # Locate PP-DTD-001 (Burj Vista) via list
        r = requests.get(f"{API}/listings", params={"limit": 50})
        items = r.json()["items"]
        matches = [it for it in items if it.get("reference") == "PP-DTD-001"]
        assert matches, "PP-DTD-001 not found in listings"
        lid = matches[0]["id"]
        det = requests.get(f"{API}/listings/{lid}").json()
        assert det.get("developer_slug") == "emaar"
        assert det.get("developer_name") == "Emaar Properties"
        assert det.get("project_slug") == "burj-vista"
        assert det.get("project_name") == "Burj Vista"


# ------------------------------------------------------------------
# Agents — 6+ with rich profile fields
# ------------------------------------------------------------------
class TestAgentsSeed:
    def test_seeded_agents_present(self):
        r = requests.get(f"{API}/agents")
        assert r.status_code == 200
        items = r.json()["items"]
        emails = {i["email"] for i in items}
        missing = SEEDED_AGENT_EMAILS - emails
        assert not missing, f"missing seeded agents: {missing}"

    def test_agent_profile_fields(self):
        r = requests.get(f"{API}/agents")
        items = r.json()["items"]
        seeded = [i for i in items if i["email"] in SEEDED_AGENT_EMAILS]
        assert len(seeded) >= 6
        for a in seeded:
            for k in ("photo_url", "bio", "languages", "specializations"):
                assert k in a, f"{a['email']} missing {k}"
            assert isinstance(a["languages"], list) and len(a["languages"]) >= 1
            assert isinstance(a["specializations"], list) and len(a["specializations"]) >= 1

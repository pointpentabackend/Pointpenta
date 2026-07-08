"""
Point Penta v2 backend tests — new endpoints for SEO, analytics,
notifications, calculators (currency, pre-qualification), views counter,
and expanded listing fields (video_url, tour_url, brochure_url,
floor_plan_url, faqs, lat/lng).
"""
import os
import uuid
import time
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
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _h(token):
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------------
# SEO — sitemap & robots
# ------------------------------------------------------------------
class TestSEO:
    def test_robots(self):
        r = requests.get(f"{API}/robots.txt")
        assert r.status_code == 200
        assert "text/plain" in r.headers.get("content-type", "")
        body = r.text
        assert "User-agent: *" in body
        assert "Disallow: /admin" in body
        assert "Disallow: /login" in body
        assert "Sitemap:" in body
        assert "/api/sitemap.xml" in body

    def test_sitemap(self):
        r = requests.get(f"{API}/sitemap.xml")
        assert r.status_code == 200
        assert "xml" in r.headers.get("content-type", "").lower()
        body = r.text
        assert body.startswith("<?xml")
        assert "<urlset" in body
        # Static routes
        for path in ["/properties", "/rent", "/off-plan", "/commercial", "/areas", "/journal", "/calculators", "/mortgage-pre-qualification"]:
            assert path in body, f"missing {path} in sitemap"
        # At least one listing detail
        assert "/properties/" in body
        # At least one area guide
        assert "/areas/" in body


# ------------------------------------------------------------------
# Views counter — call listing detail twice and verify views incremented
# ------------------------------------------------------------------
class TestViewsCounter:
    def test_views_increment(self, admin_token):
        # Get a listing
        listings = requests.get(f"{API}/listings").json()["items"]
        assert listings
        lid = listings[0]["id"]

        # Get initial views from admin analytics (top_listings has views)
        analytics0 = requests.get(f"{API}/admin/analytics", headers=_h(admin_token)).json()
        v0 = 0
        for it in analytics0["top_listings"]:
            if it["id"] == lid:
                v0 = it["views"]
                break

        # Hit the listing detail 2 times
        requests.get(f"{API}/listings/{lid}")
        requests.get(f"{API}/listings/{lid}")

        analytics1 = requests.get(f"{API}/admin/analytics", headers=_h(admin_token)).json()
        v1 = 0
        for it in analytics1["top_listings"]:
            if it["id"] == lid:
                v1 = it["views"]
                break
        # Should have increased by at least 2 (may be more if concurrent runs)
        assert v1 >= v0 + 2, f"views did not increment: {v0} -> {v1}"


# ------------------------------------------------------------------
# Currency calculator
# ------------------------------------------------------------------
class TestCurrencyCalc:
    def test_currency(self):
        r = requests.post(f"{API}/calc/currency", json={
            "aed_price": 2500000,
            "aed_inr_rate": 22.6,
            "years": 5,
            "annual_appreciation": 2.8,
        })
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ["inr_today", "inr_future", "aed_inr_future", "currency_gain_inr"]:
            assert k in d
        # 2,500,000 * 22.6 = 56,500,000
        assert abs(d["inr_today"] - 56_500_000) < 1
        # Future rate = 22.6 * 1.028^5 ≈ 25.9483
        assert abs(d["aed_inr_future"] - 25.9483) < 0.01
        # Gain should be positive
        assert d["currency_gain_inr"] > 0
        assert d["inr_future"] > d["inr_today"]


# ------------------------------------------------------------------
# Pre-qualification calculator (creates lead + notification)
# ------------------------------------------------------------------
class TestPreQualification:
    def test_prequal_creates_lead_and_notification(self, admin_token):
        email = f"TEST_prequal_{uuid.uuid4().hex[:6]}@x.com"
        name = f"TEST_Prequal_{uuid.uuid4().hex[:4]}"
        payload = {
            "monthly_income": 40000,
            "monthly_debts": 5000,
            "down_payment": 500000,
            "lead": {
                "name": name,
                "email": email,
                "phone": "+971509999999",
            },
        }
        r = requests.post(f"{API}/calc/pre-qualification", json=payload)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "max_property_value" in d
        assert "max_emi" in d
        assert "max_loan_principal" in d
        # DBR: max_emi = income*0.5 - debts = 20000-5000 = 15000
        assert abs(d["max_emi"] - 15000) < 1
        assert d["max_property_value"] > d["max_loan_principal"]

        # Verify a lead was created (find via /admin/leads by email)
        leads = requests.get(f"{API}/admin/leads", headers=_h(admin_token)).json()["items"]
        matched = [lead for lead in leads if lead.get("email") == email]
        assert matched, f"lead with email {email} not found in DB"
        assert matched[0].get("source") == "pre-qualification"

        # Verify a notification was created
        notifs = requests.get(f"{API}/admin/notifications", headers=_h(admin_token)).json()["items"]
        matched_n = [n for n in notifs if n.get("type") == "pre-qualification" and name in (n.get("title") or "")]
        assert matched_n, "pre-qualification notification not found"


# ------------------------------------------------------------------
# Lead creation triggers notification
# ------------------------------------------------------------------
class TestLeadNotification:
    def test_lead_creates_notification(self, admin_token):
        marker = f"TEST_LEAD_{uuid.uuid4().hex[:6]}"
        payload = {
            "name": marker,
            "email": f"{marker.lower()}@x.com",
            "phone": "+971501234567",
            "message": "Interested in a Palm villa",
        }
        r = requests.post(f"{API}/leads", json=payload)
        assert r.status_code == 200
        lead_id = r.json()["id"]

        notifs = requests.get(f"{API}/admin/notifications", headers=_h(admin_token)).json()["items"]
        matched = [n for n in notifs if n.get("lead_id") == lead_id]
        assert matched, "notification for lead not created"
        assert matched[0]["read"] is False
        assert marker in matched[0]["title"]


# ------------------------------------------------------------------
# Notifications
# ------------------------------------------------------------------
class TestNotifications:
    def test_list_requires_auth(self):
        r = requests.get(f"{API}/admin/notifications")
        assert r.status_code == 401

    def test_list_and_unread_filter(self, admin_token):
        # Create a lead to guarantee an unread notification
        marker = f"TEST_NREAD_{uuid.uuid4().hex[:6]}"
        requests.post(f"{API}/leads", json={
            "name": marker,
            "email": f"{marker.lower()}@x.com",
            "phone": "+971500000000",
        })

        r = requests.get(f"{API}/admin/notifications", headers=_h(admin_token))
        assert r.status_code == 200
        items = r.json()["items"]
        assert isinstance(items, list)

        r2 = requests.get(f"{API}/admin/notifications?unread_only=true", headers=_h(admin_token))
        assert r2.status_code == 200
        unread = r2.json()["items"]
        assert all(x["read"] is False for x in unread)

    def test_mark_read(self, admin_token):
        # Ensure there is at least one unread notification
        marker = f"TEST_READMARK_{uuid.uuid4().hex[:6]}"
        requests.post(f"{API}/leads", json={
            "name": marker,
            "email": f"{marker.lower()}@x.com",
            "phone": "+971500000000",
        })
        unread = requests.get(f"{API}/admin/notifications?unread_only=true", headers=_h(admin_token)).json()["items"]
        assert unread, "expected at least one unread notification"
        nid = unread[0]["id"]
        r = requests.post(f"{API}/admin/notifications/{nid}/read", headers=_h(admin_token))
        assert r.status_code == 200
        # Verify persistence
        r2 = requests.get(f"{API}/admin/notifications", headers=_h(admin_token)).json()["items"]
        m = [n for n in r2 if n["id"] == nid]
        assert m and m[0]["read"] is True


# ------------------------------------------------------------------
# Analytics
# ------------------------------------------------------------------
class TestAnalytics:
    def test_requires_auth(self):
        r = requests.get(f"{API}/admin/analytics")
        assert r.status_code == 401

    def test_analytics_shape(self, admin_token):
        r = requests.get(f"{API}/admin/analytics", headers=_h(admin_token))
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ["totals", "top_listings", "lead_stages", "communities", "daily_leads"]:
            assert k in d, f"missing key: {k}"
        # Totals
        t = d["totals"]
        for k in ["published_listings", "pending_listings", "total_leads", "unread_notifications"]:
            assert k in t
            assert isinstance(t[k], int)
        assert t["published_listings"] >= 1
        # Top listings sorted by views desc
        tl = d["top_listings"]
        assert isinstance(tl, list)
        views = [x.get("views", 0) for x in tl]
        assert views == sorted(views, reverse=True), "top_listings not sorted by views desc"
        # Communities distribution
        assert isinstance(d["communities"], list)
        if d["communities"]:
            assert "community" in d["communities"][0]
            assert "count" in d["communities"][0]
        # Daily leads is a list, at most 14
        dl = d["daily_leads"]
        assert isinstance(dl, list)
        assert len(dl) <= 14


# ------------------------------------------------------------------
# Listing fields — video/tour/brochure/floor plan/lat-lng/faqs
# ------------------------------------------------------------------
class TestListingNewFields:
    def test_put_accepts_new_fields(self, admin_token):
        # Create a listing first
        payload = {
            "title": "TEST_V2_Fields",
            "description": "A test listing for v2 field validation.",
            "listing_type": "buy",
            "property_type": "apartment",
            "price": 3000000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1200,
            "community": "Downtown Dubai",
            "images": ["https://example.com/x.jpg"],
        }
        c = requests.post(f"{API}/listings", json=payload, headers=_h(admin_token))
        assert c.status_code == 200, c.text
        lid = c.json()["id"]

        # Update with new fields
        update_payload = {
            **payload,
            "title": "TEST_V2_Fields_Updated",
            "video_url": "https://example.com/tour.mp4",
            "tour_url": "https://my.matterport.com/show/?m=abc123",
            "brochure_url": "https://example.com/brochure.pdf",
            "floor_plan_url": "https://example.com/floorplan.png",
            "latitude": 25.1972,
            "longitude": 55.2744,
            "faqs": [
                {"q": "Is parking included?", "a": "Yes, 2 covered spots."},
                {"q": "What is the service charge?", "a": "AED 22/sqft/year."},
            ],
        }
        u = requests.put(f"{API}/listings/{lid}", json=update_payload, headers=_h(admin_token))
        assert u.status_code == 200, u.text
        d = u.json()
        assert d["video_url"] == update_payload["video_url"]
        assert d["tour_url"] == update_payload["tour_url"]
        assert d["brochure_url"] == update_payload["brochure_url"]
        assert d["floor_plan_url"] == update_payload["floor_plan_url"]
        assert d["latitude"] == 25.1972
        assert d["longitude"] == 55.2744
        assert len(d["faqs"]) == 2
        assert d["faqs"][0]["q"] == "Is parking included?"

        # Verify persistence via GET
        g = requests.get(f"{API}/listings/{lid}").json()
        assert g["tour_url"] == update_payload["tour_url"]
        assert len(g["faqs"]) == 2

        # Cleanup
        requests.delete(f"{API}/listings/{lid}", headers=_h(admin_token))

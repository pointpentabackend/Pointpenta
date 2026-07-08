"""
Iteration-6 backend tests: i18n publish gating (global + per-entity),
rental admin-only visibility, expanded UAE communities, rich community detail.
"""
import os
import uuid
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


def _h(t):
    return {"Authorization": f"Bearer {t}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def agent_token():
    r = requests.post(f"{API}/auth/login", json={"email": AGENT_EMAIL, "password": AGENT_PASSWORD}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


# --------------------------------------------------------------------------
# Public / Admin i18n status
# --------------------------------------------------------------------------
class TestPublicI18nStatus:
    def test_public_status_returns_en_default(self, admin_token):
        # Reset any lang -> draft so only en is enabled (best effort)
        for lg in ("ar", "ru", "zh", "fr", "ja", "ko"):
            requests.post(f"{API}/admin/i18n/global-status",
                          json={"lang": lg, "status": "draft"},
                          headers=_h(admin_token), timeout=15)
        # Wait for cache expiry (~10s)
        import time
        time.sleep(11)
        r = requests.get(f"{API}/i18n/status", timeout=15)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["default"] == "en"
        assert "en" in d["enabled_langs"]
        # After reset, no other lang should be enabled
        assert set(d["enabled_langs"]) == {"en"}, d

    def test_admin_status_shape(self, admin_token):
        r = requests.get(f"{API}/admin/i18n/status", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "global" in d and "coverage" in d
        gl = d["global"]
        for lg in ("en", "ar", "ru", "zh", "fr", "ja", "ko"):
            assert lg in gl, f"missing {lg} in global"
        assert gl["en"] == "published"
        cov = d["coverage"]
        for ent in ("listing", "project", "community", "journal"):
            assert ent in cov, f"missing {ent} in coverage"
            assert "total" in cov[ent] and "by_lang" in cov[ent]
            for lg in ("ar", "ru", "zh", "fr", "ja", "ko"):
                assert lg in cov[ent]["by_lang"]
                assert "published" in cov[ent]["by_lang"][lg]
                assert "draft_or_review" in cov[ent]["by_lang"][lg]

    def test_admin_status_requires_staff(self):
        r = requests.get(f"{API}/admin/i18n/status", timeout=15)
        assert r.status_code in (401, 403)


# --------------------------------------------------------------------------
# Global lang publish/draft flow
# --------------------------------------------------------------------------
class TestGlobalLangPublish:
    def test_publish_ar_then_reset(self, admin_token):
        import time
        # Publish ar
        r = requests.post(f"{API}/admin/i18n/global-status",
                          json={"lang": "ar", "status": "published"},
                          headers=_h(admin_token), timeout=15)
        assert r.status_code == 200, r.text
        assert r.json()["lang"] == "ar"
        assert r.json()["status"] == "published"
        # cache invalidated → next call reflects it
        time.sleep(1)
        r2 = requests.get(f"{API}/i18n/status", timeout=15)
        assert r2.status_code == 200
        assert "ar" in r2.json()["enabled_langs"]
        # Reset back to draft
        r3 = requests.post(f"{API}/admin/i18n/global-status",
                           json={"lang": "ar", "status": "draft"},
                           headers=_h(admin_token), timeout=15)
        assert r3.status_code == 200
        time.sleep(1)
        r4 = requests.get(f"{API}/i18n/status", timeout=15)
        assert "ar" not in r4.json()["enabled_langs"]

    def test_publish_en_400(self, admin_token):
        r = requests.post(f"{API}/admin/i18n/global-status",
                          json={"lang": "en", "status": "published"},
                          headers=_h(admin_token), timeout=15)
        assert r.status_code == 400

    def test_unsupported_lang_400(self, admin_token):
        r = requests.post(f"{API}/admin/i18n/global-status",
                          json={"lang": "de", "status": "published"},
                          headers=_h(admin_token), timeout=15)
        assert r.status_code == 400

    def test_agent_forbidden(self, agent_token):
        r = requests.post(f"{API}/admin/i18n/global-status",
                          json={"lang": "ar", "status": "published"},
                          headers=_h(agent_token), timeout=15)
        assert r.status_code == 403


# --------------------------------------------------------------------------
# Entity status gating
# --------------------------------------------------------------------------
class TestEntityStatusGating:
    slug = None

    @classmethod
    def _get_slug(cls):
        if cls.slug:
            return cls.slug
        r = requests.get(f"{API}/communities", timeout=30)
        assert r.status_code == 200
        cls.slug = r.json()["items"][0]["slug"]
        return cls.slug

    def test_entity_publish_ar_with_fields(self, admin_token):
        slug = self._get_slug()
        r = requests.post(
            f"{API}/admin/i18n/entity-status",
            json={"entity": "community", "doc_id": slug, "lang": "ar",
                  "status": "published", "fields": {"name": "الاسم التجريبي"}},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 200, r.text

    def test_translation_overlay_requires_both_gates(self, admin_token):
        import time
        slug = self._get_slug()
        # Ensure global ar = draft first
        requests.post(f"{API}/admin/i18n/global-status",
                      json={"lang": "ar", "status": "draft"},
                      headers=_h(admin_token), timeout=15)
        time.sleep(1)
        # global draft → should return English
        r = requests.get(f"{API}/communities/{slug}?lang=ar", timeout=30)
        assert r.status_code == 200
        name_draft = r.json()["name"]
        assert name_draft != "الاسم التجريبي", f"unpublished lang leaked to public: {name_draft}"

        # Now flip global ar → published and re-check → overlay applied
        requests.post(f"{API}/admin/i18n/global-status",
                      json={"lang": "ar", "status": "published"},
                      headers=_h(admin_token), timeout=15)
        time.sleep(1)
        r2 = requests.get(f"{API}/communities/{slug}?lang=ar", timeout=30)
        assert r2.status_code == 200
        assert r2.json()["name"] == "الاسم التجريبي", (
            f"overlay did not apply when both gates published: got {r2.json().get('name')}"
        )

        # Now set entity back to draft — even though global is published, must fallback
        r3 = requests.post(
            f"{API}/admin/i18n/entity-status",
            json={"entity": "community", "doc_id": slug, "lang": "ar", "status": "draft"},
            headers=_h(admin_token), timeout=15,
        )
        assert r3.status_code == 200
        time.sleep(1)
        r4 = requests.get(f"{API}/communities/{slug}?lang=ar", timeout=30)
        assert r4.status_code == 200
        assert r4.json()["name"] != "الاسم التجريبي", (
            f"entity draft still leaked: {r4.json().get('name')}"
        )

        # Cleanup: reset ar back to draft globally
        requests.post(f"{API}/admin/i18n/global-status",
                      json={"lang": "ar", "status": "draft"},
                      headers=_h(admin_token), timeout=15)


# --------------------------------------------------------------------------
# Rentals admin-only
# --------------------------------------------------------------------------
class TestRentalsAdminOnly:
    def test_public_listings_rent_hidden(self):
        r = requests.get(f"{API}/listings?listing_type=rent", timeout=30)
        assert r.status_code == 200
        d = r.json()
        # There must be zero PUBLIC rentals unless admin explicitly toggled one — best-effort:
        # ensure NONE of the items have visibility != 'public'
        for it in d["items"]:
            assert it.get("visibility") == "public", (
                f"admin_only or unlabelled rental leaked to /listings: {it.get('id')}"
            )

    def test_admin_rentals_endpoint(self, admin_token):
        r = requests.get(f"{API}/admin/rentals", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert "items" in d and "total" in d

    def test_admin_rentals_forbidden_public(self):
        r = requests.get(f"{API}/admin/rentals", timeout=15)
        assert r.status_code in (401, 403)

    def test_rental_visibility_toggle(self, admin_token):
        # Create a rental via admin listings endpoint
        payload = {
            "title": f"TEST_v6 rental {uuid.uuid4().hex[:6]}",
            "listing_type": "rent",
            "property_type": "apartment",
            "community": "Dubai Marina",
            "price": 120000,
            "bedrooms": 1,
            "bathrooms": 1,
            "area_sqft": 800,
            "status": "published",
        }
        create = requests.post(f"{API}/listings", json=payload,
                               headers=_h(admin_token), timeout=30)
        if create.status_code != 200:
            pytest.skip(f"cannot create rental for test: {create.status_code} {create.text[:200]}")
        lid = create.json().get("id") or create.json().get("_id")
        assert lid

        # Default visibility should be admin_only (via migration) OR unset → treated as admin_only
        # Public GET must return 404 unless visibility=public
        r = requests.get(f"{API}/listings/{lid}", timeout=15)
        assert r.status_code == 404, (
            f"rental accessible via public endpoint before publish: {r.status_code}"
        )

        # Toggle public
        r2 = requests.post(
            f"{API}/admin/rentals/{lid}/visibility?visibility=public",
            headers=_h(admin_token), timeout=15,
        )
        assert r2.status_code == 200
        assert r2.json()["visibility"] == "public"

        # Now public GET succeeds
        r3 = requests.get(f"{API}/listings/{lid}", timeout=15)
        assert r3.status_code == 200

        # And listings?listing_type=rent should include it
        r4 = requests.get(f"{API}/listings?listing_type=rent", timeout=15)
        assert r4.status_code == 200
        ids = [it["id"] for it in r4.json()["items"]]
        assert lid in ids

        # Toggle back admin_only
        r5 = requests.post(
            f"{API}/admin/rentals/{lid}/visibility?visibility=admin_only",
            headers=_h(admin_token), timeout=15,
        )
        assert r5.status_code == 200
        r6 = requests.get(f"{API}/listings/{lid}", timeout=15)
        assert r6.status_code == 404

        # Cleanup: delete rental
        requests.delete(f"{API}/admin/listings/{lid}", headers=_h(admin_token), timeout=15)


# --------------------------------------------------------------------------
# Communities count + hero communities present
# --------------------------------------------------------------------------
class TestCommunitiesInventory:
    def test_communities_count_and_emirates(self):
        r = requests.get(f"{API}/communities", timeout=30)
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 60, f"expected >=60 communities, got {len(items)}"
        emirates = {(it.get("emirate") or "").strip() for it in items}
        for e in ("Dubai", "Abu Dhabi", "Sharjah", "Ras Al Khaimah", "Ajman", "Fujairah"):
            assert e in emirates, f"missing emirate {e} in {emirates}"

    def test_hero_communities_present(self):
        r = requests.get(f"{API}/communities", timeout=30)
        items = r.json()["items"]
        slugs = {it["slug"] for it in items}
        must_have = [
            "palm-jumeirah", "downtown-dubai", "business-bay",
            "al-marjan-island", "yas-island", "saadiyat-island",
            "aljada", "al-zorah", "fujairah-beachfront",
        ]
        missing = [s for s in must_have if s not in slugs]
        assert not missing, f"missing communities: {missing}"


# --------------------------------------------------------------------------
# Rich community detail
# --------------------------------------------------------------------------
class TestCommunityDetail:
    def test_downtown_dubai_shape(self):
        r = requests.get(f"{API}/communities/downtown-dubai", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        for key in ("projects", "off_plan_projects", "ready_projects",
                    "developers", "listings", "agents", "related_blogs"):
            assert key in d, f"missing key {key} in community detail"
            assert isinstance(d[key], list), f"{key} not a list"
        # Listings must not include any rental / admin_only
        for lst in d["listings"]:
            assert lst.get("listing_type") != "rent", f"rental leaked into community detail: {lst.get('id')}"
            assert lst.get("visibility") != "admin_only"


# --------------------------------------------------------------------------
# Bulk translate saves DRAFT only, does NOT leak to public
# --------------------------------------------------------------------------
class TestBulkTranslateDraftOnly:
    def test_bulk_saves_draft_no_public_leak(self, admin_token):
        import time
        # Ensure fr global is 'not_started' / 'draft'
        requests.post(f"{API}/admin/i18n/global-status",
                      json={"lang": "fr", "status": "draft"},
                      headers=_h(admin_token), timeout=15)
        time.sleep(1)
        # Trigger bulk translate for fr, limit=1 to keep it snappy
        r = requests.post(
            f"{API}/admin/translate/bulk",
            params={"entity": "community", "langs": "fr", "limit": 1},
            headers=_h(admin_token), timeout=180,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert "note" in d
        assert "draft" in d["note"].lower(), d["note"]

        # Now ensure that lang=fr on any community still returns English (not_started/draft global)
        c = requests.get(f"{API}/communities", timeout=30)
        first_slug = c.json()["items"][0]["slug"]
        en = requests.get(f"{API}/communities/{first_slug}", timeout=15).json()
        fr = requests.get(f"{API}/communities/{first_slug}?lang=fr", timeout=15).json()
        # Since fr is not published globally, name should equal English
        assert fr.get("name") == en.get("name"), (
            f"machine-draft leaked to public despite global fr=draft: {fr.get('name')} vs {en.get('name')}"
        )

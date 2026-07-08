"""V7 tests — Iteration 8: UAE developers expansion + Home page fixes.

Covers:
- GET /api/developers returns >=80 items across >=7 emirates
- Emirate query filter narrows to Abu Dhabi (>=11)
- GET /api/developers/aldar-properties returns correct factual data
- GET /api/developers/emaar-properties returns correct factual data
- Regression: i18n public status endpoint still works
- Regression: /api/listings admin-only rentals still hidden from public
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://penta-realty-uae.preview.emergentagent.com").rstrip("/")

TARGET_EMIRATES = {"Dubai", "Abu Dhabi", "Sharjah", "Ras Al Khaimah", "Ajman", "Fujairah", "Umm Al Quwain"}


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---------------------------------------------------------------------------
# Developers listing
# ---------------------------------------------------------------------------
class TestDevelopersList:
    def test_list_returns_at_least_80(self, api):
        r = api.get(f"{BASE_URL}/api/developers")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 80, f"Expected >=80 developers, got {len(items)}"

    def test_covers_seven_emirates(self, api):
        r = api.get(f"{BASE_URL}/api/developers")
        items = r.json()["items"]
        emirates = {x.get("emirate") for x in items if x.get("emirate")}
        missing = TARGET_EMIRATES - emirates
        assert not missing, f"Missing emirates: {missing}"

    def test_filter_abu_dhabi(self, api):
        r = api.get(f"{BASE_URL}/api/developers", params={"emirate": "Abu Dhabi"})
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 11, f"Expected >=11 Abu Dhabi developers, got {len(items)}"
        for it in items:
            emirates = [it.get("emirate")] + (it.get("emirates_of_operation") or [])
            assert "Abu Dhabi" in emirates, f"Non-Abu-Dhabi dev returned: {it.get('slug')}"

    def test_each_dev_has_logo_and_name(self, api):
        r = api.get(f"{BASE_URL}/api/developers")
        items = r.json()["items"]
        no_logo = [x["slug"] for x in items if not x.get("logo")]
        no_name = [x for x in items if not x.get("name")]
        assert not no_name, f"Developers without name: {no_name}"
        # Logo may be optional for legacy 8 seed demos — allow up to 10 missing
        assert len(no_logo) <= 10, f"Too many dev without logo: {no_logo}"


# ---------------------------------------------------------------------------
# Individual developer detail
# ---------------------------------------------------------------------------
class TestDeveloperDetail:
    def test_emaar_properties(self, api):
        r = api.get(f"{BASE_URL}/api/developers/emaar-properties")
        assert r.status_code == 200
        d = r.json()
        assert d["name"] == "Emaar Properties"
        assert d["year_established"] == 1997
        assert "Dubai" in (d.get("headquarters") or "")
        assert d["website"] == "https://www.emaar.com"
        assert d.get("logo")
        assert d.get("description")

    def test_aldar_properties(self, api):
        r = api.get(f"{BASE_URL}/api/developers/aldar-properties")
        assert r.status_code == 200
        d = r.json()
        assert d["name"] == "Aldar Properties"
        assert d["year_established"] == 2004
        assert d.get("emirate") == "Abu Dhabi"
        assert "Abu Dhabi" in (d.get("headquarters") or "")
        assert d.get("website")
        assert d.get("logo")

    def test_not_found(self, api):
        r = api.get(f"{BASE_URL}/api/developers/no-such-dev-xyz")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Regression — i18n public status
# ---------------------------------------------------------------------------
class TestI18nRegression:
    def test_i18n_status_enabled_langs(self, api):
        r = api.get(f"{BASE_URL}/api/i18n/status")
        assert r.status_code == 200
        d = r.json()
        assert "en" in d.get("enabled_langs", []), "English must always be enabled"


# ---------------------------------------------------------------------------
# Regression — Rentals hidden from public /listings
# ---------------------------------------------------------------------------
class TestListingsRegression:
    def test_public_listings_no_rentals(self, api):
        r = api.get(f"{BASE_URL}/api/listings")
        assert r.status_code == 200
        items = r.json().get("items", [])
        assert len(items) > 0
        # No admin-only or rentals leaked
        for x in items:
            assert x.get("visibility") != "admin_only"
            assert x.get("listing_type") != "rent"


# ---------------------------------------------------------------------------
# Regression — Public stats used on Home page
# ---------------------------------------------------------------------------
class TestPublicStats:
    def test_stats_public(self, api):
        r = api.get(f"{BASE_URL}/api/stats/public")
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d.get("listings"), int)
        assert isinstance(d.get("communities"), int)
        assert isinstance(d.get("agents"), int)

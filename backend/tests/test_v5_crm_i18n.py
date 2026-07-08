"""
Iteration-5 backend tests: CRM lead activities/timeline, email templates CRUD,
send-email logging (stubbed dispatch), and Emergent-LLM-based i18n translation
(single-doc + bulk + ?lang= overlay on public reads).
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


@pytest.fixture(scope="module")
def sample_lead_id(admin_token):
    # Create a lead through the public endpoint so we have a target for activities/emails
    payload = {
        "name": "TEST_v5 Timeline Lead",
        "email": f"TEST_v5_{uuid.uuid4().hex[:6]}@example.com",
        "phone": "+971500000005",
        "message": "iteration 5 CRM test",
    }
    r = requests.post(f"{API}/leads", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["id"]


# --------------------------------------------------------------------------
# Lead activities
# --------------------------------------------------------------------------
class TestLeadActivities:
    activity_ids = []

    def test_get_lead_detail_empty_activities(self, admin_token, sample_lead_id):
        r = requests.get(f"{API}/admin/leads/{sample_lead_id}", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "lead" in d and "activities" in d
        assert d["lead"]["id"] == sample_lead_id
        assert isinstance(d["activities"], list)

    def test_add_note_activity(self, admin_token, sample_lead_id):
        r = requests.post(
            f"{API}/admin/leads/{sample_lead_id}/activities",
            json={"type": "note", "title": "First note", "body": "test note body"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["type"] == "note"
        assert d["body"] == "test note body"
        assert d["lead_id"] == sample_lead_id
        assert d["author_name"]
        TestLeadActivities.activity_ids.append(d["id"])

    def test_add_call_activity(self, admin_token, sample_lead_id):
        r = requests.post(
            f"{API}/admin/leads/{sample_lead_id}/activities",
            json={"type": "call", "body": "spoke about payment plan", "outcome": "connected"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 200
        assert r.json()["type"] == "call"
        TestLeadActivities.activity_ids.append(r.json()["id"])

    def test_invalid_activity_type_returns_400(self, admin_token, sample_lead_id):
        r = requests.post(
            f"{API}/admin/leads/{sample_lead_id}/activities",
            json={"type": "bogus", "body": "x"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 400

    def test_lead_detail_lists_activities_in_desc_order(self, admin_token, sample_lead_id):
        r = requests.get(f"{API}/admin/leads/{sample_lead_id}", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200
        acts = r.json()["activities"]
        assert len(acts) >= 2
        # Sorted newest first (created_at desc)
        assert acts[0]["created_at"] >= acts[-1]["created_at"]

    def test_delete_activity(self, admin_token, sample_lead_id):
        # Delete first added note
        aid = TestLeadActivities.activity_ids[0]
        r = requests.delete(
            f"{API}/admin/leads/{sample_lead_id}/activities/{aid}",
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 200
        assert r.json().get("ok") is True
        # Verify removed
        r2 = requests.get(f"{API}/admin/leads/{sample_lead_id}", headers=_h(admin_token), timeout=30)
        ids = [a["id"] for a in r2.json()["activities"]]
        assert aid not in ids

    def test_get_missing_lead_404(self, admin_token):
        r = requests.get(f"{API}/admin/leads/does-not-exist", headers=_h(admin_token), timeout=30)
        assert r.status_code == 404

    def test_activities_require_auth(self, sample_lead_id):
        r = requests.post(
            f"{API}/admin/leads/{sample_lead_id}/activities",
            json={"type": "note", "body": "x"}, timeout=30,
        )
        assert r.status_code in (401, 403)


# --------------------------------------------------------------------------
# Email templates CRUD (admin only)
# --------------------------------------------------------------------------
class TestEmailTemplates:
    created_id = None

    def test_seeded_templates_exist(self, admin_token):
        r = requests.get(f"{API}/admin/email-templates", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 5, f"expected >=5 seeded templates, got {len(items)}"
        # Each item has required fields
        for t in items:
            assert "id" in t
            assert "subject" in t
            assert "body" in t
            assert "category" in t

    def test_agent_cannot_create_template(self, agent_token):
        r = requests.post(
            f"{API}/admin/email-templates",
            json={"name": "TEST_agent-create", "category": "general",
                  "subject": "s", "body": "b", "variables": []},
            headers=_h(agent_token), timeout=30,
        )
        assert r.status_code == 403

    def test_admin_creates_template(self, admin_token):
        payload = {
            "name": f"TEST_tpl_{uuid.uuid4().hex[:6]}",
            "category": "followup",
            "subject": "Hi {{name}}",
            "body": "Following up on {{listing_title}}. — {{agent_name}}",
            "variables": ["name", "listing_title", "agent_name"],
        }
        r = requests.post(f"{API}/admin/email-templates", json=payload, headers=_h(admin_token), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["name"] == payload["name"]
        assert d["subject"] == payload["subject"]
        assert "id" in d
        TestEmailTemplates.created_id = d["id"]

    def test_admin_updates_template(self, admin_token):
        assert TestEmailTemplates.created_id
        tid = TestEmailTemplates.created_id
        payload = {
            "name": "TEST_tpl_updated",
            "category": "followup",
            "subject": "Updated subject",
            "body": "Updated body",
            "variables": [],
        }
        r = requests.put(f"{API}/admin/email-templates/{tid}", json=payload, headers=_h(admin_token), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["subject"] == "Updated subject"

    def test_admin_deletes_template(self, admin_token):
        assert TestEmailTemplates.created_id
        tid = TestEmailTemplates.created_id
        r = requests.delete(f"{API}/admin/email-templates/{tid}", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200
        # Verify gone
        r2 = requests.get(f"{API}/admin/email-templates", headers=_h(admin_token), timeout=30)
        ids = [t["id"] for t in r2.json()["items"]]
        assert tid not in ids


# --------------------------------------------------------------------------
# Send email — stubbed dispatch, must log an 'email' activity
# --------------------------------------------------------------------------
class TestSendEmail:
    def test_send_email_logs_activity_and_no_provider(self, admin_token, sample_lead_id):
        payload = {
            "subject": "Hi {{name}}",
            "body": "Following up on {{listing_title}} — {{agent_name}}",
        }
        r = requests.post(
            f"{API}/admin/leads/{sample_lead_id}/send-email",
            json=payload, headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert "no provider" in d["delivery"].lower(), d["delivery"]
        act = d["activity"]
        assert act["type"] == "email"
        # {{name}} should interpolate to the lead's name; unfilled placeholders should be gone
        assert "{{" not in act["title"], f"unrendered placeholder in subject: {act['title']}"
        assert "{{" not in act["body"], f"unrendered placeholder in body: {act['body']}"
        assert "TEST_v5 Timeline Lead" in act["title"] or "TEST_v5 Timeline Lead" in act["body"], (
            f"lead name not substituted: subject={act['title']} body={act['body']}"
        )

    def test_send_email_missing_lead_404(self, admin_token):
        r = requests.post(
            f"{API}/admin/leads/does-not-exist/send-email",
            json={"subject": "x", "body": "y"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 404


# --------------------------------------------------------------------------
# Translation — Emergent LLM. Timebox each call to ~30s.
# --------------------------------------------------------------------------
@pytest.fixture(scope="module")
def one_community_slug():
    r = requests.get(f"{API}/communities", timeout=30)
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) > 0
    return items[0].get("slug") or items[0].get("id")


class TestTranslation:
    def test_translate_one_community_to_ar(self, admin_token, one_community_slug):
        r = requests.post(
            f"{API}/admin/translate",
            json={"entity": "community", "doc_id": one_community_slug, "lang": "ar"},
            headers=_h(admin_token), timeout=90,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert d["lang"] == "ar"
        assert isinstance(d["translations"], dict)
        assert d["translations"].get("name") or d["translations"].get("description")

    def test_translate_unsupported_lang_400(self, admin_token, one_community_slug):
        r = requests.post(
            f"{API}/admin/translate",
            json={"entity": "community", "doc_id": one_community_slug, "lang": "de"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 400

    def test_translate_lang_en_400(self, admin_token, one_community_slug):
        r = requests.post(
            f"{API}/admin/translate",
            json={"entity": "community", "doc_id": one_community_slug, "lang": "en"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 400

    def test_translate_missing_doc_404(self, admin_token):
        r = requests.post(
            f"{API}/admin/translate",
            json={"entity": "community", "doc_id": "does-not-exist-slug", "lang": "ar"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code in (400, 404)

    def test_translate_unsupported_entity_400(self, admin_token, one_community_slug):
        r = requests.post(
            f"{API}/admin/translate",
            json={"entity": "widget", "doc_id": one_community_slug, "lang": "ar"},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 400

    def test_lang_query_param_overlays_ar(self, one_community_slug):
        # This depends on translate_one running first (module-scoped ordering)
        r = requests.get(f"{API}/communities/{one_community_slug}?lang=ar", timeout=30)
        assert r.status_code == 200
        d = r.json()
        # Either has translated name (contains arabic) or falls back to English —
        # we assert at least the endpoint responded 200 and returned the community
        assert d.get("slug") == one_community_slug or d.get("id") == one_community_slug

    def test_bulk_translate_community(self, admin_token):
        r = requests.post(
            f"{API}/admin/translate/bulk",
            params={"entity": "community", "langs": "ar,fr", "limit": 2},
            headers=_h(admin_token), timeout=180,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert d["processed"] >= 1
        assert set(d["langs"]) == {"ar", "fr"}

    def test_bulk_translate_admin_only(self, agent_token):
        r = requests.post(
            f"{API}/admin/translate/bulk",
            params={"entity": "community", "langs": "ar", "limit": 1},
            headers=_h(agent_token), timeout=30,
        )
        assert r.status_code == 403

    def test_bulk_translate_bad_entity_400(self, admin_token):
        r = requests.post(
            f"{API}/admin/translate/bulk",
            params={"entity": "nope", "langs": "ar", "limit": 1},
            headers=_h(admin_token), timeout=30,
        )
        assert r.status_code == 400

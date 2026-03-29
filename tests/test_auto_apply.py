from fastapi.testclient import TestClient
from types import SimpleNamespace

from app.main import app  # noqa: E402


def test_auto_apply_route_basic(monkeypatch):
    client = TestClient(app)

    async def fake_collect(_url, max_results, listing_template, site_domain, proxy=None):
        return [{"url": "https://www.olx.pl/job/1?utm_source=x", "title": "Plumber", "company": "Fix", "location": "Warsaw"}]

    async def fake_fetch(_url, proxy=None):
        return "<html><body><a href='/apply' data-qa='apply-now'>Apply</a><form><button type='submit'>Send</button></form></body></html>"

    async def fake_search_template(*args, **kwargs):
        return SimpleNamespace(
            id=1,
            template_json={"listing_link_selector": "a[href*='/job/']", "next_page_selector": None},
        )

    async def fake_apply_template(*args, **kwargs):
        return SimpleNamespace(
            id=2,
            template_json={
                "apply_button": {"selector": "a[data-qa='apply-now']", "action": "click", "redirect_url": None},
                "form": {"exists": True, "container": "form", "fields": [], "submit_button": {"selector": "button[type='submit']"}},
                "external": {"is_external": False, "url": None, "site_type": "other"},
                "confidence": 0.95,
            },
        )

    async def fake_apply_to_job(**kwargs):
        return {"status": "sent", "error": None, "captcha_encountered": False}

    monkeypatch.setattr("app.api.auto_apply.scraper_service.collect_job_listings_with_template", fake_collect)
    monkeypatch.setattr("app.api.auto_apply.scraper_service.fetch_page_html", fake_fetch)
    monkeypatch.setattr("app.api.auto_apply.scraper_service.apply_to_job", fake_apply_to_job)
    monkeypatch.setattr("app.api.auto_apply.template_manager.get_or_create_search_list_template", fake_search_template)
    monkeypatch.setattr("app.api.auto_apply.template_manager.get_or_create_apply_template", fake_apply_template)

    payload = {
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw", "experience": "junior", "employment_type": "full_time"},
        "user": {"email": "test@example.com", "full_name": "Jan Kowalski", "phone": "+48123"},
        "settings": {"max_applications": 1, "delay_between": 0, "stop_on_captcha": False},
    }
    resp = client.post("/api/auto-apply", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["summary"]["attempted"] <= 1


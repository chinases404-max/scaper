import pytest

from app.core.scraper import ScraperCollectionError, ScraperService


def test_selector_exists():
    svc = ScraperService()
    html = "<html><body><form id='app-form'><button type='submit'>Go</button></form></body></html>"
    assert svc.selector_exists(html, "#app-form")
    assert svc.selector_exists(html, "button[type='submit']")


def test_find_missing_selectors():
    svc = ScraperService()
    html = "<html><body><form><button type='submit'>Go</button></form></body></html>"
    template = {
        "apply_button": {"selector": "a.apply"},
        "form": {"container": "form", "fields": [{"selector": "input[name='email']"}], "submit_button": {"selector": "button"}},
    }
    missing = svc.find_missing_selectors(html, template)
    assert "apply_button.selector" in missing
    assert any("form.fields" in m for m in missing)


@pytest.mark.asyncio
async def test_collect_raises_without_runtime():
    svc = ScraperService()
    with pytest.raises(ScraperCollectionError):
        await svc.collect_job_listings("https://example.com", 3, proxy=None)


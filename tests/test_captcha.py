import pytest

from app.services.captcha import CaptchaService


@pytest.mark.asyncio
async def test_no_captcha_html_returns_true():
    svc = CaptchaService()
    ok, err, token = await svc.solve_if_needed("<html>ok</html>", "https://example.com")
    assert ok is True
    assert err is None
    assert token is None


def test_extract_site_key():
    svc = CaptchaService()
    html = "<div class='g-recaptcha' data-sitekey='abc123'></div>"
    assert svc._extract_site_key(html) == "abc123"


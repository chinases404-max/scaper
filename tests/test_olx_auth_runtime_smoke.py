from __future__ import annotations

import os

import pytest

from app.auth.cookie_manager import CookieManager
from app.auth.olx_auth import OLXAuthenticator
from app.services.auth_service import AuthService


class CountingOLXAuthenticator(OLXAuthenticator):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    async def login(self, email: str, password: str) -> list[dict]:
        self.calls += 1
        return await super().login(email=email, password=password)


@pytest.mark.asyncio
async def test_runtime_olx_login_then_cookie_reuse(tmp_path):
    email = os.getenv("OLX_TEST_EMAIL", "").strip()
    password = os.getenv("OLX_TEST_PASSWORD", "").strip()

    if not email or not password:
        pytest.skip("Set OLX_TEST_EMAIL and OLX_TEST_PASSWORD to run runtime smoke test")
    if "{" in email or "}" in email or "{" in password or "}" in password:
        pytest.skip("Replace placeholder credentials with real OLX_TEST_EMAIL and OLX_TEST_PASSWORD values")

    cookie_manager = CookieManager(cookies_dir=str(tmp_path))
    authenticator = CountingOLXAuthenticator()
    auth_service = AuthService(cookie_manager=cookie_manager, olx_authenticator=authenticator)

    user_data = {
        "id": email,
        "email": email,
        "password": password,
    }

    cookies_first = await auth_service.get_cookies(email, user_data, domain="olx")
    assert cookies_first, "First run should return cookies from real OLX login"
    assert authenticator.calls == 1

    cookie_file = tmp_path / f"user_{email.replace('@', '_').replace('.', '_')}_olx_cookies.json"
    assert cookie_file.exists(), "Cookie file should be created after first login"

    cookies_second = await auth_service.get_cookies(email, user_data, domain="olx")
    assert cookies_second, "Second run should load cookies from file"
    assert authenticator.calls == 1, "Second run must not trigger login when cookies are valid"

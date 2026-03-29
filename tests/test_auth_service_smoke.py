from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.auth.cookie_manager import CookieManager
from app.services.auth_service import AuthService


class FakeOLXAuthenticator:
    def __init__(self) -> None:
        self.calls = 0

    async def login(self, email: str, password: str) -> list[dict]:
        self.calls += 1
        return [
            {
                "name": "access_token",
                "value": "token-123",
                "domain": ".olx.pl",
                "path": "/",
                "httpOnly": True,
                "secure": True,
                "sameSite": "Lax",
                "expires": (datetime.now(timezone.utc) + timedelta(days=1)).timestamp(),
            }
        ]


@pytest.mark.asyncio
async def test_auth_service_smoke_login_then_cookie_reuse(tmp_path):
    cookie_manager = CookieManager(cookies_dir=str(tmp_path))
    fake_auth = FakeOLXAuthenticator()
    service = AuthService(cookie_manager=cookie_manager, olx_authenticator=fake_auth)

    user_data = {
        "id": "1",
        "email": "user@example.com",
        "password": "secret",
    }

    cookies_first = await service.get_cookies("1", user_data, domain="olx")
    assert fake_auth.calls == 1
    assert cookies_first

    cookie_file = tmp_path / "user_1_olx_cookies.json"
    assert cookie_file.exists()

    cookies_second = await service.get_cookies("1", user_data, domain="olx")
    assert fake_auth.calls == 1
    assert cookies_second == cookies_first

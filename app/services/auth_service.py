from __future__ import annotations

from typing import Any

from app.auth.cookie_manager import CookieManager
from app.auth.olx_auth import OLXAuthError, OLXAuthenticator
from app.services.logger import LoggerService


class AuthService:
    def __init__(self, cookie_manager: CookieManager | None = None, olx_authenticator: OLXAuthenticator | None = None) -> None:
        self.cookie_manager = cookie_manager or CookieManager()
        self.olx_authenticator = olx_authenticator or OLXAuthenticator()
        self.logger = LoggerService("auto_apply.auth_service")

    async def get_cookies(self, user_id: str, user_data: dict[str, Any], domain: str = "olx") -> list[dict[str, Any]]:
        uid = str(user_id)
        email = user_data.get("email")
        password = user_data.get("password")

        cached = self.cookie_manager.load_cookies(uid, domain)
        if self.cookie_manager.has_valid_cookies(uid, domain):
            if cached:
                self.logger.info("cookies_loaded_from_cache", user_id=uid, domain=domain, count=len(cached))
                return cached
        elif cached:
            self.cookie_manager.delete_cookies(uid, domain)
            self.logger.info("stale_cookies_removed", user_id=uid, domain=domain)

        if not email or not password:
            self.logger.warning("auth_credentials_missing", user_id=uid, domain=domain)
            return []

        self.logger.info("auth_login_required", user_id=uid, domain=domain)
        try:
            cookies = await self.olx_authenticator.login(email=email, password=password)
            if cookies:
                self.cookie_manager.save_cookies(uid, domain, cookies)
                self.logger.info("cookies_saved_after_login", user_id=uid, domain=domain, count=len(cookies))
            return cookies
        except OLXAuthError as exc:
            self.logger.warning("auth_login_failed", user_id=uid, domain=domain, error=str(exc))
            return []
        except Exception as exc:
            self.logger.error("auth_unexpected_error", user_id=uid, domain=domain, error=str(exc))
            return []

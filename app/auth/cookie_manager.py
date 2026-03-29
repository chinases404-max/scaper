from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services.logger import LoggerService


class CookieManager:
    def __init__(self, cookies_dir: str = "cookies") -> None:
        self.cookies_dir = Path(cookies_dir)
        self.cookies_dir.mkdir(parents=True, exist_ok=True)
        self.logger = LoggerService("auto_apply.cookie_manager")

    def _normalize_user_id(self, user_id: str) -> str:
        return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in user_id)

    def _normalize_domain(self, domain: str) -> str:
        lowered = domain.strip().lower()
        if not lowered:
            return "site"
        if "olx" in lowered:
            return "olx"
        return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in lowered)

    def _cookie_file_path(self, user_id: str, domain: str) -> Path:
        safe_user_id = self._normalize_user_id(user_id)
        safe_domain = self._normalize_domain(domain)
        return self.cookies_dir / f"user_{safe_user_id}_{safe_domain}_cookies.json"

    def save_cookies(self, user_id: str, domain: str, cookies: list[dict[str, Any]]) -> Path:
        target = self._cookie_file_path(user_id, domain)
        payload = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "domain": domain,
            "cookies": cookies,
        }
        target.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
        self.logger.info("cookies_saved", user_id=user_id, domain=domain, path=str(target), count=len(cookies))
        return target

    def load_cookies(self, user_id: str, domain: str) -> list[dict[str, Any]] | None:
        target = self._cookie_file_path(user_id, domain)
        if not target.exists():
            return None

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            cookies = raw.get("cookies") if isinstance(raw, dict) else raw
            if not isinstance(cookies, list):
                self.logger.warning("cookies_file_invalid_format", user_id=user_id, domain=domain, path=str(target))
                return None
            return cookies
        except Exception as exc:
            self.logger.warning(
                "cookies_file_load_failed",
                user_id=user_id,
                domain=domain,
                path=str(target),
                error=str(exc),
            )
            return None

    def has_valid_cookies(self, user_id: str, domain: str) -> bool:
        cookies = self.load_cookies(user_id, domain)
        if not cookies:
            return False

        now_ts = datetime.now(timezone.utc).timestamp()
        has_non_expired = False
        for cookie in cookies:
            if not isinstance(cookie, dict):
                continue
            expires = cookie.get("expires")
            if expires is None or expires in {-1, 0}:
                has_non_expired = True
                continue
            try:
                expires_ts = float(expires)
            except (TypeError, ValueError):
                continue
            if expires_ts > now_ts:
                has_non_expired = True
        if not has_non_expired:
            self.logger.info("cookies_expired", user_id=user_id, domain=domain)
        return has_non_expired

    def delete_cookies(self, user_id: str, domain: str) -> bool:
        target = self._cookie_file_path(user_id, domain)
        if not target.exists():
            return False
        target.unlink()
        self.logger.info("cookies_deleted", user_id=user_id, domain=domain, path=str(target))
        return True

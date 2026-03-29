from __future__ import annotations

import os
from collections import deque
from datetime import datetime, timedelta, timezone

import httpx

from app.config import settings


class ProxyService:
    def __init__(self) -> None:
        raw_pool = os.getenv("PROXY_POOL", settings.proxy_pool)
        proxies = [p.strip() for p in raw_pool.split(",") if p.strip()]
        self._pool = deque(proxies)
        self._bad_until: dict[str, datetime] = {}

    @property
    def has_proxies(self) -> bool:
        return bool(self._pool)

    def _is_bad(self, proxy: str) -> bool:
        until = self._bad_until.get(proxy)
        if not until:
            return False
        if datetime.now(timezone.utc) >= until:
            self._bad_until.pop(proxy, None)
            return False
        return True

    def get_next_proxy(self) -> str | None:
        if not self._pool:
            return None
        for _ in range(len(self._pool)):
            proxy = self._pool[0]
            self._pool.rotate(-1)
            if not self._is_bad(proxy):
                return proxy
        return None

    def mark_bad(self, proxy: str, cooldown_seconds: int = 600) -> None:
        self._bad_until[proxy] = datetime.now(timezone.utc) + timedelta(seconds=cooldown_seconds)

    async def validate_proxy(self, proxy: str) -> bool:
        try:
            async with httpx.AsyncClient(proxy=proxy, timeout=10) as client:
                response = await client.get("http://httpbin.org/ip")
                return response.status_code == 200
        except Exception:
            return False

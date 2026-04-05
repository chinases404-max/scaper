from __future__ import annotations

from typing import Any, Protocol
from urllib.parse import urlparse


class SiteService(Protocol):
    name: str
    domains: tuple[str, ...]

    def matches_url(self, url: str) -> bool: ...

    def build_search_url(
        self,
        *,
        base_url: str,
        filters: dict[str, object],
        slugify: Any,
        profession_translations: dict[str, str],
        logger: Any,
    ) -> str | None: ...

    def search_listing_template(self) -> dict[str, Any] | None: ...

    async def prepare_context(self, *, context: Any, url: str, user_data: dict[str, Any], logger: Any) -> None: ...

    async def apply(
        self,
        *,
        page: Any,
        url: str,
        template: dict[str, Any],
        user_data: dict[str, Any],
        logger: Any,
        exc_text: Any,
        captcha_service: Any,
        stop_on_captcha: bool,
    ) -> dict[str, Any] | None: ...


class BaseSiteService:
    name = "base"
    domains: tuple[str, ...] = ()

    def matches_url(self, url: str) -> bool:
        domain = urlparse(url).netloc.lower()
        return any(d in domain for d in self.domains)

    def build_search_url(
        self,
        *,
        base_url: str,
        filters: dict[str, object],
        slugify: Any,
        profession_translations: dict[str, str],
        logger: Any,
    ) -> str | None:
        return None

    def search_listing_template(self) -> dict[str, Any] | None:
        return None

    async def prepare_context(self, *, context: Any, url: str, user_data: dict[str, Any], logger: Any) -> None:
        return None

    async def apply(
        self,
        *,
        page: Any,
        url: str,
        template: dict[str, Any],
        user_data: dict[str, Any],
        logger: Any,
        exc_text: Any,
        captcha_service: Any,
        stop_on_captcha: bool,
    ) -> dict[str, Any] | None:
        return None

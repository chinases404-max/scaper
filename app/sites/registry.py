from __future__ import annotations

from app.sites.base import BaseSiteService
from app.sites.gowork import GoWorkSiteService
from app.sites.olx import OLXSiteService


class SiteRegistry:
    def __init__(self) -> None:
        self._services: dict[str, BaseSiteService] = {}

    def register(self, service: BaseSiteService) -> None:
        self._services[service.name.lower()] = service

    def for_site_name(self, site_name: str | None) -> BaseSiteService | None:
        if not site_name:
            return None
        return self._services.get(site_name.strip().lower())

    def for_url(self, url: str) -> BaseSiteService | None:
        for service in self._services.values():
            if service.matches_url(url):
                return service
        return None


_SITE_REGISTRY: SiteRegistry | None = None


def get_site_registry() -> SiteRegistry:
    global _SITE_REGISTRY
    if _SITE_REGISTRY is None:
        registry = SiteRegistry()
        registry.register(OLXSiteService())
        registry.register(GoWorkSiteService())
        _SITE_REGISTRY = registry
    return _SITE_REGISTRY

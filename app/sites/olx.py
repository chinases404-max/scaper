from __future__ import annotations

from typing import Any

from app.sites.base import BaseSiteService


_CATEGORY_KEYWORDS = {
    "montaz-serwis": {"plumber", "electrician", "welder", "hvac"},
    "budowa-remonty": {"construction", "renovation", "handyman"},
    "transport": {"driver", "delivery", "logistics"},
    "produkcja-przemysl": {"warehouse", "factory", "production"},
}


class OLXSiteService(BaseSiteService):
    name = "olx"
    domains = ("olx.pl",)

    def _olx_category_for_profession(self, profession_key: str) -> str:
        for category, keywords in _CATEGORY_KEYWORDS.items():
            if profession_key in keywords:
                return category
        return "praca"

    def build_search_url(
        self,
        *,
        base_url: str,
        filters: dict[str, object],
        slugify: Any,
        profession_translations: dict[str, str],
        logger: Any,
    ) -> str | None:
        profession_raw = str(filters.get("profession") or "").strip()
        location_raw = str(filters.get("location") or "").strip()
        if not profession_raw or not location_raw:
            logger.warning("olx_url_fallback_missing_fields", profession=profession_raw, location=location_raw)
            return None

        profession_key = slugify(profession_raw)
        profession_slug = profession_translations.get(profession_key)
        if not profession_slug:
            logger.warning("olx_url_fallback_unknown_profession", profession=profession_raw)
            return None

        city_slug = slugify(location_raw)
        if not city_slug:
            logger.warning("olx_url_fallback_unknown_city", location=location_raw)
            return None

        category = self._olx_category_for_profession(profession_key)
        return f"https://www.olx.pl/praca/{category}/{city_slug}/q-{profession_slug}/"

    async def prepare_context(self, *, context: Any, url: str, user_data: dict[str, Any], logger: Any) -> None:
        if not user_data.get("email") or not user_data.get("password"):
            return
        # Lazy import keeps auth dependencies isolated from core scraper wiring.
        from app.services.auth_service import AuthService

        auth_service = AuthService()
        auth_user_id = user_data.get("id") or user_data.get("email")
        cookies = await auth_service.get_cookies(str(auth_user_id), user_data, domain="olx")
        if cookies:
            await context.add_cookies(cookies)
            logger.info("cookies_loaded", count=len(cookies), user_id=str(auth_user_id))

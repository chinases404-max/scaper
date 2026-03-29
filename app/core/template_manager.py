from __future__ import annotations

from datetime import timedelta
import re
import unicodedata
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ai_service import AIService, AIServiceError
from app.core.scraper import ScraperService
from app.models import Template, TemplateType, utcnow
from app.sites.registry import get_site_registry
from app.services.logger import LoggerService


PROFESSION_TRANSLATIONS = {
    "plumber": "hydraulik",
    "electrician": "elektryk",
    "welder": "spawacz",
    "driver": "kierowca",
    "warehouse": "magazynier",
    "construction": "budowlaniec",
    "cook": "kucharz",
    "cleaner": "sprzataczka",
    "nurse": "pielegniarka",
    "developer": "programista",
}


class TemplateManager:
    def __init__(self, ai_service: AIService, scraper: ScraperService, logger: LoggerService) -> None:
        self.ai_service = ai_service
        self.scraper = scraper
        self.logger = logger

    def _is_fresh(self, template: Template) -> bool:
        last_verified = template.last_verified
        if last_verified is None:
            return False
        
        # Handle timezone-aware/naive datetime comparison
        cutoff = utcnow() - timedelta(days=4)
        
        # If last_verified is naive, make it aware with UTC
        if last_verified.tzinfo is None:
            from datetime import timezone
            last_verified = last_verified.replace(tzinfo=timezone.utc)
        
        # If cutoff is naive, make it aware with UTC
        if cutoff.tzinfo is None:
            from datetime import timezone
            cutoff = cutoff.replace(tzinfo=timezone.utc)
        
        return last_verified >= cutoff

    def _next_version(self, existing: Template | None) -> int:
        return (existing.version + 1) if existing else 1

    @staticmethod
    def _slugify_segment(value: str) -> str:
        normalized = unicodedata.normalize("NFKD", value)
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        lowered = ascii_text.lower().strip()
        lowered = re.sub(r"[^a-z0-9\s-]", "", lowered)
        lowered = re.sub(r"[\s_]+", "-", lowered)
        lowered = re.sub(r"-+", "-", lowered).strip("-")
        return lowered

    def _fallback_query_url(self, base_url: str, filters: dict[str, object]) -> str:
        query = urlencode({k: v for k, v in filters.items() if v is not None})
        return f"{base_url}?{query}" if query else base_url

    def build_search_url(self, site_name: str, base_url: str, filters: dict[str, object]) -> str:
        site_service = get_site_registry().for_site_name(site_name)
        if site_service:
            built = site_service.build_search_url(
                base_url=base_url,
                filters=filters,
                slugify=self._slugify_segment,
                profession_translations=PROFESSION_TRANSLATIONS,
                logger=self.logger,
            )
            if built:
                return built
        return self._fallback_query_url(base_url, filters)

    async def get_or_create_search_list_template(
        self,
        db: Session,
        search_query_id: int,
        site_config_id: int,
        search_url: str,
    ) -> Template:
        stmt = (
            select(Template)
            .where(
                Template.search_query_id == search_query_id,
                Template.template_type == TemplateType.SEARCH_LIST,
                Template.is_active.is_(True),
            )
            .order_by(Template.version.desc())
        )
        existing = db.execute(stmt).scalars().first()
        if existing and self._is_fresh(existing):
            return existing

        site_service = get_site_registry().for_url(search_url)
        static_payload = site_service.search_listing_template() if site_service else None
        if static_payload:
            static_payload["filters_hint"] = search_url
            template = Template(
                search_query_id=search_query_id,
                site_config_id=site_config_id,
                template_type=TemplateType.SEARCH_LIST,
                template_json=static_payload,
                version=self._next_version(existing),
                last_verified=utcnow(),
                confidence=1.0,
                is_active=True,
            )
            db.add(template)
            db.commit()
            db.refresh(template)
            self.logger.info("search_list_template_created_static", template_id=template.id, version=template.version)
            return template

        html = await self.scraper.fetch_page_html(search_url)
        try:
            payload = await self.ai_service.analyze_search_list_page(html)
        except AIServiceError as exc:
            self.logger.error("search_list_template_ai_failed", search_url=search_url, error=str(exc))
            raise

        listing_selector = payload.get("listing_link_selector")
        if not listing_selector or not self.scraper.selector_exists(html, listing_selector):
            self.logger.error("search_list_template_invalid", search_url=search_url, selector=listing_selector)
            raise AIServiceError("search_list_template_selector_invalid")

        payload["filters_hint"] = search_url
        template = Template(
            search_query_id=search_query_id,
            site_config_id=site_config_id,
            template_type=TemplateType.SEARCH_LIST,
            template_json=payload,
            version=self._next_version(existing),
            last_verified=utcnow(),
            confidence=0.9,
            is_active=True,
        )
        db.add(template)
        db.commit()
        db.refresh(template)
        self.logger.info("search_list_template_created", template_id=template.id, version=template.version)
        return template

    async def get_or_create_apply_template(
        self,
        db: Session,
        *,
        search_query_id: int | None,
        site_config_id: int | None,
        domain: str | None,
        first_job_url: str,
        force_refresh: bool = False,
    ) -> Template:
        stmt = (
            select(Template)
            .where(
                Template.template_type == TemplateType.APPLY_FORM,
                Template.is_active.is_(True),
                Template.search_query_id == search_query_id if search_query_id is not None else Template.search_query_id.is_(None),
                Template.domain == domain if domain else Template.domain.is_(None),
            )
            .order_by(Template.version.desc())
        )
        existing = db.execute(stmt).scalars().first()
        if existing and self._is_fresh(existing) and not force_refresh:
            return existing

        html = await self.scraper.fetch_page_html(first_job_url)
        ai_result = await self.ai_service.analyze_job_page(html)
        broken = self.scraper.find_missing_selectors(html, ai_result)
        field_count = len(ai_result.get("form", {}).get("fields", [])) or 1
        if broken and len(broken) > (field_count / 2):
            ai_result = await self.ai_service.fix_broken_selectors(html, ai_result, broken)

        final_broken = self.scraper.find_missing_selectors(html, ai_result)
        if final_broken:
            ai_result["confidence"] = min(float(ai_result.get("confidence", 0.0)), 0.3)
            self.logger.warning("ai_template_has_broken_selectors", broken=final_broken, url=first_job_url)

        template = Template(
            search_query_id=search_query_id,
            site_config_id=site_config_id,
            domain=domain,
            template_type=TemplateType.APPLY_FORM,
            template_json=ai_result,
            confidence=float(ai_result.get("confidence", 0.0)),
            version=self._next_version(existing),
            last_verified=utcnow(),
            is_active=True,
        )
        db.add(template)
        db.commit()
        db.refresh(template)
        self.logger.info("apply_template_created", template_id=template.id, version=template.version, domain=domain)
        return template

    def mark_template_for_update(self, db: Session, template: Template) -> None:
        template.last_verified = utcnow() - timedelta(days=5)
        db.add(template)
        db.commit()
        self.logger.warning("template_marked_for_update", template_id=template.id)


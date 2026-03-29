from __future__ import annotations

import asyncio

from celery import Celery
from sqlalchemy import select

from app.config import settings
from app.core.ai_service import AIService
from app.core.scraper import ScraperService
from app.core.template_manager import TemplateManager
from app.database import SessionLocal
from app.models import SearchQuery, SiteConfig
from app.services.logger import LoggerService


CELERY_BROKER_URL = settings.celery_broker_url
CELERY_RESULT_BACKEND = settings.celery_result_backend

celery_app = Celery("auto_apply_workers", broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)
logger = LoggerService("auto_apply.worker")
scraper = ScraperService()
ai = AIService()
template_manager = TemplateManager(ai_service=ai, scraper=scraper, logger=logger)


@celery_app.task(name="scrape_job_listings")
def scrape_job_listings(search_url: str, max_results: int = 50) -> list[dict]:
    return asyncio.run(scraper.collect_job_listings(search_url=search_url, max_results=max_results))


@celery_app.task(name="apply_to_job")
def apply_to_job(job_url: str, template_json: dict, user_data: dict) -> dict:
    async def _run() -> dict:
        html = await scraper.fetch_page_html(job_url)
        from app.services.captcha import CaptchaService

        captcha = CaptchaService()
        return await scraper.apply_to_job(
            url=job_url,
            html=html,
            template=template_json,
            user_data=user_data,
            captcha_service=captcha,
            stop_on_captcha=False,
        )

    return asyncio.run(_run())


@celery_app.task(name="refresh_old_templates")
def refresh_old_templates(limit: int = 100) -> int:
    async def _run() -> int:
        refreshed = 0
        db = SessionLocal()
        try:
            stale_queries = db.execute(select(SearchQuery).limit(limit)).scalars().all()
            for sq in stale_queries:
                site = db.get(SiteConfig, sq.site_config_id)
                if not site:
                    continue
                await template_manager.get_or_create_search_list_template(
                    db,
                    search_query_id=sq.id,
                    site_config_id=site.id,
                    search_url=sq.search_url,
                )
                refreshed += 1
            return refreshed
        finally:
            db.close()

    return asyncio.run(_run())


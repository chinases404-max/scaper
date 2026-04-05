from __future__ import annotations

import asyncio
import hashlib
import heapq
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from prometheus_client import Counter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ai_service import AIService
from app.core.scraper import ApplicationSubmissionError, ScraperCollectionError, ScraperRuntimeError, ScraperService
from app.core.template_manager import PROFESSION_TRANSLATIONS, TemplateManager
from app.core.url_classifier import classify_url
from app.database import get_db
from app.models import (
    Application,
    ApplicationStatus,
    JobListing,
    SearchQuery,
    SiteConfig,
    Template,
    User,
    utcnow,
)
from app.schemas import AutoApplyRequest, AutoApplyResponse, JobResultSchema, SummarySchema
from app.services.captcha import CaptchaService
from app.services.logger import LoggerService
from app.services.proxy import ProxyService
from app.services.rate_limiter import RateLimiter
from app.services.websocket import WebSocketManager


router = APIRouter(prefix="/api", tags=["auto-apply"])

logger = LoggerService("auto_apply.route")
proxy_service = ProxyService()
captcha_service = CaptchaService()
scraper_service = ScraperService()
ai_service = AIService()
template_manager = TemplateManager(ai_service=ai_service, scraper=scraper_service, logger=logger)
rate_limiter = RateLimiter()
ws_manager = WebSocketManager()
jobs_processed_total = Counter("auto_apply_jobs_processed_total", "Total processed jobs", ["site", "status"])

SITE_PRESETS = {
    "olx": {"domain": "olx.pl", "base_url": "https://www.olx.pl/praca/"},
    "gowork": {"domain": "gowork.pl", "base_url": "https://www.gowork.pl/praca/"},
    "pracuj": {"domain": "pracuj.pl", "base_url": "https://www.pracuj.pl/praca"},
    "nofluff": {"domain": "nofluffjobs.com", "base_url": "https://nofluffjobs.com/pl/jobs"},
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _build_query_hash(site_name: str, filters: dict[str, Any]) -> str:
    packed = f"{site_name}:{sorted(filters.items())}"
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    clean_params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if not k.lower().startswith("utm_")]
    clean_query = urlencode(clean_params)
    clean_path = re.sub(r";jsessionid=.*$", "", parsed.path, flags=re.IGNORECASE)
    return urlunparse((parsed.scheme, parsed.netloc, clean_path, parsed.params, clean_query, ""))


def get_job_hash(title: str | None, company: str | None, location: str | None, url: str | None = None) -> str:
    t = (title or "").strip().lower()
    c = (company or "").strip().lower()
    l = (location or "").strip().lower()
    # When listing metadata is sparse, include URL to avoid collapsing different jobs into one hash.
    u = normalize_url(url).strip().lower() if url else ""
    return hashlib.sha256(f"{t}|{c}|{l}|{u}".encode("utf-8")).hexdigest()


def _score_priority(classification: str, discovered_at: datetime) -> float:
    freshness = max(0.0, 1_000_000_000 - discovered_at.timestamp()) * -1
    class_score = {
        "internal": 100.0,
        "external_known": 70.0,
        "external_unknown": 50.0,
        "unknown": 10.0,
    }.get(classification, 10.0)
    return class_score + (freshness / 1_000_000_000)


def _slugify_token(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_text.lower().strip()
    lowered = re.sub(r"[^a-z0-9\s-]", "", lowered)
    lowered = re.sub(r"[\s_]+", "-", lowered)
    lowered = re.sub(r"-+", "-", lowered).strip("-")
    return lowered


def _filter_gowork_jobs(raw_jobs: list[dict[str, Any]], filters: dict[str, Any]) -> list[dict[str, Any]]:
    profession_raw = str(filters.get("profession") or "").strip()
    location_raw = str(filters.get("location") or "").strip()

    profession_slug = _slugify_token(profession_raw)
    profession_slug = PROFESSION_TRANSLATIONS.get(profession_slug, profession_slug)
    city_slug = _slugify_token(location_raw)

    filtered: list[dict[str, Any]] = []
    for job in raw_jobs:
        url = str(job.get("url") or "").lower()
        if not url:
            continue

        # GoWork job URLs commonly include city near the tail as ",<city>".
        city_match = True if not city_slug else (f",{city_slug}" in url or f"/{city_slug}" in url)
        profession_match = True if not profession_slug else profession_slug in url

        if city_match and profession_match:
            filtered.append(job)

    return filtered if filtered else raw_jobs


def _dedupe_jobs_by_normalized_url(raw_jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for job in raw_jobs:
        url = str(job.get("url") or "").strip()
        if not url:
            continue
        key = normalize_url(url)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(job)
    return deduped


async def _get_or_create_user(db: Session, payload_user: dict[str, Any]) -> User:
    user = None
    if payload_user.get("id"):
        user = db.get(User, payload_user["id"])
    if not user:
        stmt = select(User).where(User.email == payload_user["email"])
        user = db.execute(stmt).scalars().first()
    if user:
        user.full_name = payload_user.get("full_name")
        user.phone = payload_user.get("phone")
        user.resume_url = payload_user.get("resume_url")
        user.experience_years = payload_user.get("experience_years")
        user.skills = payload_user.get("skills")
        user.updated_at = utcnow()
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    user = User(
        id=payload_user.get("id") or str(uuid4()),
        email=payload_user["email"],
        full_name=payload_user.get("full_name"),
        phone=payload_user.get("phone"),
        resume_url=payload_user.get("resume_url"),
        experience_years=payload_user.get("experience_years"),
        skills=payload_user.get("skills", []),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _get_or_create_site(db: Session, site_name: str) -> SiteConfig:
    normalized = site_name.strip().lower()
    if normalized not in SITE_PRESETS:
        raise HTTPException(status_code=400, detail=f"Unsupported site_name: {site_name}")
    stmt = select(SiteConfig).where(SiteConfig.name == normalized)
    site = db.execute(stmt).scalars().first()
    if site:
        return site
    preset = SITE_PRESETS[normalized]
    site = SiteConfig(name=normalized, domain=preset["domain"], base_url=preset["base_url"], rate_limit_per_minute=20)
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


def _get_or_create_search_query(db: Session, site: SiteConfig, filters: dict[str, Any]) -> SearchQuery:
    query_hash = _build_query_hash(site.name, filters)
    stmt = select(SearchQuery).where(SearchQuery.query_hash == query_hash)
    sq = db.execute(stmt).scalars().first()
    search_url = template_manager.build_search_url(site.name, site.base_url, filters)
    if sq:
        sq.last_used_at = utcnow()
        sq.search_url = search_url
        db.add(sq)
        db.commit()
        db.refresh(sq)
        return sq
    sq = SearchQuery(site_config_id=site.id, filters_json=filters, query_hash=query_hash, search_url=search_url)
    db.add(sq)
    db.commit()
    db.refresh(sq)
    return sq


async def _collect_with_retries(
    search_url: str,
    max_results: int,
    listing_template: dict[str, Any],
    site_domain: str,
) -> list[dict[str, Any]]:
    max_retries = 3
    last_error: Exception | None = None
    for attempt in range(max_retries):
        proxy = proxy_service.get_next_proxy()
        if proxy and not await proxy_service.validate_proxy(proxy):
            proxy_service.mark_bad(proxy, cooldown_seconds=300)
            proxy = proxy_service.get_next_proxy()
        attempt_had_non_error_execution = False
        for current_proxy in ([proxy, None] if proxy else [None]):
            try:
                jobs = await scraper_service.collect_job_listings_with_template(
                    search_url,
                    max_results=max_results,
                    listing_template=listing_template,
                    site_domain=site_domain,
                    proxy=current_proxy,
                )
                attempt_had_non_error_execution = True
                if jobs:
                    return jobs
                if current_proxy is None:
                    logger.warning("no_jobs_found_retry", search_url=search_url, attempt=attempt + 1)
            except Exception as exc:
                last_error = exc
                error_text = str(exc).strip() or f"{exc.__class__.__name__}: {repr(exc)}"
                logger.error("collect_retry_failed", search_url=search_url, attempt=attempt + 1, error=error_text)
                if current_proxy:
                    proxy_service.mark_bad(current_proxy)
                    continue
                if isinstance(exc, ScraperRuntimeError):
                    break
        if attempt_had_non_error_execution:
            # Ignore stale errors from previous attempts if we could execute collection without exception.
            last_error = None
        await scraper_service.site_backoff(attempt + 1)

    if last_error:
        raise ScraperCollectionError(str(last_error)) from last_error
    return []


def _upsert_job_listing(db: Session, search_query_id: int, raw: dict[str, Any]) -> JobListing:
    normalized = normalize_url(raw["url"])
    job_hash = get_job_hash(raw.get("title"), raw.get("company"), raw.get("location"), raw.get("url"))
    stmt = select(JobListing).where(JobListing.search_query_id == search_query_id, JobListing.job_hash == job_hash)
    existing = db.execute(stmt).scalars().first()
    if existing:
        existing.url = raw["url"]
        existing.normalized_url = normalized
        existing.title = raw.get("title") or existing.title
        existing.company = raw.get("company") or existing.company
        existing.location = raw.get("location") or existing.location
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return existing
    job = JobListing(
        search_query_id=search_query_id,
        url=raw["url"],
        normalized_url=normalized,
        job_hash=job_hash,
        title=raw.get("title"),
        company=raw.get("company"),
        location=raw.get("location"),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _load_existing_attempts(db: Session, session_id: str) -> set[int]:
    stmt = select(Application.job_listing_id).where(Application.session_id == session_id)
    rows = db.execute(stmt).all()
    return {row[0] for row in rows}


@router.websocket("/auto-apply/ws")
async def auto_apply_ws(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


@router.post("/auto-apply", response_model=AutoApplyResponse)
async def auto_apply(payload: AutoApplyRequest, db: Session = Depends(get_db)) -> AutoApplyResponse:
    session_id = payload.settings.resume_session_id or f"sess_{uuid4().hex[:12]}"
    warnings: list[str] = []
    results: list[JobResultSchema] = []
    attempted = 0
    successful = 0
    failed = 0
    captcha_encountered = 0

    logger.info("auto_apply_started", session_id=session_id, site_name=payload.site_name, user_email=payload.user.email)

    user_data = payload.user.model_dump()
    if not user_data.get("id"):
        user_data["id"] = payload.user.email
    if payload.site_name.strip().lower() == "olx" and (not user_data.get("email") or not user_data.get("password")):
        logger.warning("olx_credentials_missing_in_user_data", session_id=session_id, has_email=bool(user_data.get("email")))

    user = await _get_or_create_user(db, payload.user.model_dump())
    site = _get_or_create_site(db, payload.site_name)
    search_query = _get_or_create_search_query(db, site, payload.filters.model_dump())

    try:
        search_template = await template_manager.get_or_create_search_list_template(
            db=db,
            search_query_id=search_query.id,
            site_config_id=site.id,
            search_url=search_query.search_url,
        )
    except Exception as exc:
        logger.error("search_template_failed", session_id=session_id, site_name=site.name, error=str(exc))
        raise HTTPException(status_code=502, detail=f"Search template generation failed: {exc}") from exc

    try:
        raw_jobs = await _collect_with_retries(
            search_query.search_url,
            max_results=max(payload.settings.max_applications * 2, 20),
            listing_template=search_template.template_json,
            site_domain=site.domain,
        )
        
    except ScraperCollectionError as exc:
        logger.error("collect_jobs_failed", session_id=session_id, site_name=site.name, error=str(exc))
        raise HTTPException(status_code=502, detail=f"Job scraping failed: {exc}") from exc

    if site.name == "gowork" and raw_jobs:
        original_count = len(raw_jobs)
        raw_jobs = _filter_gowork_jobs(raw_jobs, payload.filters.model_dump())
        if len(raw_jobs) != original_count:
            logger.info(
                "gowork_jobs_filtered_by_request",
                before=original_count,
                after=len(raw_jobs),
                location=payload.filters.location,
                profession=payload.filters.profession,
            )

    if raw_jobs:
        before_dedupe = len(raw_jobs)
        raw_jobs = _dedupe_jobs_by_normalized_url(raw_jobs)
        if len(raw_jobs) != before_dedupe:
            logger.info("jobs_deduplicated_by_url", before=before_dedupe, after=len(raw_jobs), site_name=site.name)

    if not raw_jobs:
        return AutoApplyResponse(
            success=False,
            session_id=session_id,
            summary=SummarySchema(total_found=0, attempted=0, successful=0, failed=0, captcha_encountered=0),
            results=[],
            warnings=["No jobs found or site unavailable"],
        )

    jobs: list[JobListing] = []
    for raw in raw_jobs:
        job = _upsert_job_listing(db, search_query.id, raw)
        class_info = classify_url(job.url, site.domain)
        job.classification = class_info["classification"]
        job.is_external = class_info["is_external"]
        job.external_domain = class_info["domain"]
        job.priority_score = _score_priority(job.classification, job.discovered_at)
        db.add(job)
        db.commit()
        db.refresh(job)
        jobs.append(job)

    first_internal = next((j for j in jobs if j.classification == "internal"), jobs[0])
    try:
        await template_manager.get_or_create_apply_template(
            db,
            search_query_id=search_query.id,
            site_config_id=site.id,
            domain=None,
            first_job_url=first_internal.url,
        )
    except Exception as exc:
        logger.error("apply_template_bootstrap_failed", session_id=session_id, url=first_internal.url, error=str(exc))
        raise HTTPException(status_code=502, detail=f"Apply template generation failed: {exc}") from exc

    existing_attempts = _load_existing_attempts(db, session_id=session_id)
    heap: list[tuple[float, int]] = []
    for job in jobs:
        if job.id not in existing_attempts:
            heapq.heappush(heap, (-job.priority_score, job.id))

    max_to_process = payload.settings.max_applications
    min_spacing_seconds = max(payload.settings.delay_between, int(60 / max(site.rate_limit_per_minute, 1)))
    anti_bot_triggered = False

    while heap and attempted < max_to_process:
        _, job_id = heapq.heappop(heap)
        job = db.get(JobListing, job_id)
        if not job:
            continue

        app_record = Application(
            session_id=session_id,
            user_id=user.id,
            job_listing_id=job.id,
            status=ApplicationStatus.PROCESSING.value,
            attempted_at=_utcnow(),
            resume_state={"queue_remaining": len(heap)},
        )
        db.add(app_record)
        db.commit()
        db.refresh(app_record)

        try:
            template: Template
            if job.classification == "internal":
                template = await template_manager.get_or_create_apply_template(
                    db,
                    search_query_id=search_query.id,
                    site_config_id=site.id,
                    domain=None,
                    first_job_url=job.url,
                )
            else:
                template = await template_manager.get_or_create_apply_template(
                    db,
                    search_query_id=None,
                    site_config_id=None,
                    domain=job.external_domain,
                    first_job_url=job.url,
                )
                if job.classification == "external_unknown":
                    warnings.append(f"Created new external template for {job.external_domain}")
            app_record.template_id = template.id

            apply_result: dict[str, Any] | None = None
            max_retries = 3
            for retry in range(max_retries):
                await rate_limiter.wait_if_needed(job.external_domain or site.domain, site.rate_limit_per_minute)
                proxy = proxy_service.get_next_proxy()
                if not proxy and proxy_service.has_proxies:
                    logger.warning("no_healthy_proxy_waiting", session_id=session_id, wait_seconds=60)
                    await asyncio.sleep(60)
                    continue
                try:
                    logger.info(
                        "ABOUT_TO_APPLY",
                        url=job.url,
                        job_index=attempted + 1,
                        total_jobs=len(jobs),
                        retry=retry + 1,
                    )
                    apply_result = await scraper_service.apply_to_job(
                        url=job.url,
                        template=template.template_json,
                        user_data=user_data,
                        captcha_service=captcha_service,
                        stop_on_captcha=payload.settings.stop_on_captcha,
                        proxy=proxy,
                    )
                    app_record.proxy_used = proxy
                    app_record.retries = retry
                    break
                except ApplicationSubmissionError as exc:
                    app_record.retries = retry + 1
                    app_record.error = f"apply_exception: {exc}"
                    logger.error(
                        "apply_submission_error",
                        session_id=session_id,
                        job_id=job.id,
                        retry=retry + 1,
                        error=str(exc),
                    )
                    if proxy:
                        proxy_service.mark_bad(proxy)
                    if retry == max_retries - 1:
                        raise
                    await asyncio.sleep(2**retry)
                except Exception as exc:
                    app_record.retries = retry + 1
                    app_record.error = f"apply_exception: {exc}"
                    if proxy:
                        proxy_service.mark_bad(proxy)
                    if retry == max_retries - 1:
                        raise
                    await asyncio.sleep(2**retry)

            if not apply_result:
                app_record.status = ApplicationStatus.FAILED.value
                app_record.error = app_record.error or "apply_failed_after_retries"
                failed += 1
                results.append(JobResultSchema(job_title=job.title, company=job.company, status="failed", error=app_record.error))
                jobs_processed_total.labels(site=site.name, status="failed").inc()
            elif apply_result["status"] == "sent":
                app_record.status = ApplicationStatus.SENT.value
                app_record.error = None
                app_record.submitted_at = _utcnow()
                successful += 1
                results.append(
                    JobResultSchema(job_title=job.title, company=job.company, status="sent", applied_at=app_record.submitted_at)
                )
                jobs_processed_total.labels(site=site.name, status="sent").inc()
            else:
                app_record.status = ApplicationStatus.FAILED.value
                app_record.error = apply_result.get("error") or "unknown_apply_error"
                if apply_result.get("captcha_encountered"):
                    app_record.captcha_encountered = True
                    captcha_encountered += 1
                    if payload.settings.stop_on_captcha:
                        warnings.append("Stopped due to captcha and stop_on_captcha=true")
                if app_record.error == "selector_not_found":
                    warnings.append(f"Selector mismatch for job {job.url}, template marked for update")
                    template_manager.mark_template_for_update(db, template)
                if app_record.error == "login_required":
                    warnings.append("Login required on target site; authenticate and persist cookies before retry")
                if app_record.error == "anti_bot_challenge":
                    warnings.append(
                        "Anti-bot challenge detected on target site; stopping remaining attempts for this session to avoid repeated blocks"
                    )
                    anti_bot_triggered = True
                failed += 1
                results.append(JobResultSchema(job_title=job.title, company=job.company, status="failed", error=app_record.error))
                jobs_processed_total.labels(site=site.name, status="failed").inc()

            app_record.resume_state = {"queue_remaining": len(heap), "updated_at": _utcnow().isoformat()}
            db.add(app_record)
            db.commit()
            attempted += 1

            await ws_manager.broadcast_progress(
                session_id,
                {
                    "processed": attempted,
                    "total": len(jobs),
                    "successful": successful,
                    "failed": failed,
                    "current_job": job.title,
                    "status": app_record.status,
                },
            )

            if payload.settings.stop_on_captcha and app_record.captcha_encountered:
                break
            if anti_bot_triggered and site.name == "gowork":
                logger.warning("stopping_due_to_antibot", session_id=session_id, site_name=site.name, attempted=attempted)
                break
            await asyncio.sleep(min_spacing_seconds)
        except Exception as exc:
            app_record.status = ApplicationStatus.FAILED.value
            app_record.error = f"unexpected_error: {exc}"
            app_record.resume_state = {"queue_remaining": len(heap), "updated_at": _utcnow().isoformat()}
            db.add(app_record)
            db.commit()
            attempted += 1
            failed += 1
            results.append(JobResultSchema(job_title=job.title, company=job.company, status="failed", error=app_record.error))
            jobs_processed_total.labels(site=site.name, status="failed").inc()
            logger.error("job_processing_failed", session_id=session_id, job_id=job.id, error=str(exc))

    summary = SummarySchema(
        total_found=len(jobs),
        attempted=attempted,
        successful=successful,
        failed=failed,
        captcha_encountered=captcha_encountered,
    )
    return AutoApplyResponse(
        success=(failed == 0 and (successful > 0 or attempted == 0)),
        session_id=session_id,
        summary=summary,
        results=results,
        warnings=list(dict.fromkeys(warnings)),
    )


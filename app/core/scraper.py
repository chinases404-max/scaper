from __future__ import annotations

import asyncio
import random
import re
import sys
from typing import Any
from urllib.parse import urlparse, urlunparse

from app.sites.registry import get_site_registry
from app.services.captcha import CaptchaService
from app.services.logger import LoggerService

try:
    from playwright.async_api import async_playwright
except Exception:  # pragma: no cover
    async_playwright = None


# User Agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
]

# Accept-Language variants
ACCEPT_LANGUAGES = [
    "pl-PL,pl;q=0.9,en-US;q=0.8,en;q=0.7",
    "pl,en;q=0.9,en-US;q=0.8",
    "en-US,en;q=0.9,pl;q=0.8",
    "pl-PL,pl;q=0.9",
]

# Viewport sizes
VIEWPORT_SIZES = [
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
    {"width": 1600, "height": 900},
    {"width": 1920, "height": 1080},
]

# Device scale factors
DEVICE_SCALE_FACTORS = [1, 1.25, 1.5, 2]

# Timezones
TIMEZONES = ["Europe/Warsaw", "Europe/Berlin", "Europe/Prague", "Europe/Vienna"]

# Locales
LOCALES = ["pl-PL", "pl", "en-US", "en"]


class ScraperService:
    def __init__(self) -> None:
        self.logger = LoggerService("auto_apply.scraper")
        self.site_registry = get_site_registry()
        self._last_ua_index = 0

    def _exc_text(self, exc: Exception) -> str:
        text = str(exc).strip()
        if text:
            return text
        return f"{exc.__class__.__name__}: {repr(exc)}"

    def _random_ua(self) -> str:
        """Rotate User-Agent"""
        self._last_ua_index = (self._last_ua_index + 1) % len(USER_AGENTS)
        return USER_AGENTS[self._last_ua_index]

    def _random_viewport(self) -> dict[str, int]:
        """Random viewport size"""
        return random.choice(VIEWPORT_SIZES).copy()

    def _random_delay(self, min_sec: float = 1.0, max_sec: float = 3.0) -> asyncio.Task:
        """Random delay to mimic human behavior"""
        return asyncio.sleep(random.uniform(min_sec, max_sec))

    async def _inject_stealth_scripts(self, page: Any) -> None:
        """Inject JavaScript to hide automation traces"""
        await page.add_init_script("""
            // Hide webdriver property
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            
            // Fake plugins (real browsers have plugins)
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            
            // Fake mimeTypes
            Object.defineProperty(navigator, 'mimeTypes', {
                get: () => [1, 2, 3]
            });
            
            // Fake languages
            Object.defineProperty(navigator, 'languages', {
                get: () => ['pl-PL', 'pl', 'en-US', 'en']
            });
            
            // Fake chrome runtime
            window.chrome = {
                runtime: {},
                loadTimes: function() {},
                csi: function() {},
                app: {}
            };
            
            // Remove playwright traces
            delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
            delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
            delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
            
            // Fake permissions
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                    Promise.resolve({ state: Notification.permission }) :
                    originalQuery(parameters)
            );
            
            // Randomize canvas fingerprint
            const originalToDataURL = HTMLCanvasElement.prototype.toDataURL;
            HTMLCanvasElement.prototype.toDataURL = function(type) {
                if (type === 'image/png' && this.width === 220 && this.height === 220) {
                    const context = this.getContext('2d');
                    const imageData = context.getImageData(0, 0, this.width, this.height);
                    // Add random noise to canvas fingerprint
                    for (let i = 0; i < imageData.data.length; i += 4) {
                        imageData.data[i] += Math.random() * 2;
                    }
                    context.putImageData(imageData, 0, 0);
                }
                return originalToDataURL.apply(this, arguments);
            };
            
            // Fake WebGL vendor
            const randomChoice = (arr) => arr[Math.floor(Math.random() * arr.length)];
            const getParameter = WebGLRenderingContext.prototype.getParameter;
            WebGLRenderingContext.prototype.getParameter = function(parameter) {
                if (parameter === 37445) {
                    return randomChoice(['Intel Inc.', 'NVIDIA Corporation', 'AMD']);
                }
                if (parameter === 37446) {
                    return randomChoice(['Intel Iris OpenGL Engine', 'GeForce GTX 1060/PCIe/SSE2', 'AMD Radeon Pro 5500M']);
                }
                return getParameter(parameter);
            };
        """)

    async def _human_like_scroll(self, page: Any, scrolls: int = 3) -> None:
        """Scroll like a human with random pauses"""
        for _ in range(scrolls):
            distance = random.randint(300, 800)
            await page.evaluate(f"window.scrollBy(0, {distance})")
            await self._random_delay(0.5, 1.5)
            
            # Sometimes scroll back a bit
            if random.random() < 0.3:
                back_distance = random.randint(50, 200)
                await page.evaluate(f"window.scrollBy(0, -{back_distance})")
                await self._random_delay(0.3, 0.8)

    async def _random_mouse_movement(self, page: Any) -> None:
        """Simulate random mouse movements"""
        viewport = page.viewport_size
        if not viewport:
            return
        
        for _ in range(random.randint(3, 7)):
            x = random.randint(0, viewport['width'])
            y = random.randint(0, viewport['height'])
            await page.mouse.move(x, y)
            await self._random_delay(0.1, 0.3)

    async def _dismiss_cookie_banners(self, page: Any) -> None:
        """Dismiss cookie banners with more selectors"""
        selectors = [
            "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
            "button#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
            "#onetrust-accept-btn-handler",
            "button#onetrust-accept-btn-handler",
            "button:has-text('Zezwól na wszystkie')",
            "button:has-text('Akceptuj')",
            "button:has-text('Akceptuję')",
            "button:has-text('Zaakceptuj')",
            "button:has-text('Accept all')",
            "button:has-text('Accept')",
            "button:has-text('Zamknij')",
            "[aria-label='Close']",
            "button[aria-label='Zamknij']",
            "button[aria-label='Close']",
            ".cookie-accept",
            ".cookie__button",
            "button.cookie-consent__button",
        ]
        
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.click(timeout=3000)
                    await self._random_delay(0.3, 0.6)
                    self.logger.info("cookie_banner_dismissed", selector=selector)
                    return
            except Exception:
                continue

        # Best-effort fallback for persistent overlays
        try:
            await page.evaluate(
                """
                () => {
                    const selectors = [
                        '#CybotCookiebotDialog',
                        '#onetrust-consent-sdk',
                        '#onetrust-policy',
                        '#onetrust-banner-sdk',
                        '.cookie-consent',
                        '.cookie-banner'
                    ];
                    for (const selector of selectors) {
                        const el = document.querySelector(selector);
                        if (el) {
                            el.style.display = 'none';
                            el.style.pointerEvents = 'none';
                        }
                    }
                    const overlays = document.querySelectorAll('.onetrust-pc-dark-filter, .ot-fade-in');
                    overlays.forEach((el) => {
                        el.style.display = 'none';
                        el.style.pointerEvents = 'none';
                    });
                }
                """
            )
        except Exception:
            pass

    async def _close_gowork_modals(self, page: Any) -> None:
        """Close GoWork specific modals (cookie banner and subscription modal)"""
        # Close cookie banner
        try:
            cookie_btn = page.locator("#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll").first
            if await cookie_btn.count() > 0 and await cookie_btn.is_visible():
                await cookie_btn.click()
                await self._random_delay(1, 2)
                self.logger.info("gowork_cookie_banner_closed")
        except Exception as e:
            self.logger.warning("gowork_cookie_banner_close_failed", error=str(e))
        
        # Close subscription modal (X button)
        try:
            close_btn = page.locator("button.g-modal__close-modal-button").first
            if await close_btn.count() > 0 and await close_btn.is_visible():
                await close_btn.click()
                await self._random_delay(1, 2)
                self.logger.info("gowork_subscription_modal_closed")
        except Exception as e:
            self.logger.warning("gowork_subscription_modal_close_failed", error=str(e))
        
        # Try to close any other modals with X
        try:
            x_button = page.locator("button:has-text('×')").first
            if await x_button.count() > 0 and await x_button.is_visible():
                await x_button.click()
                await self._random_delay(0.5, 1)
                self.logger.info("gowork_x_button_clicked")
        except Exception:
            pass

    def _ensure_playwright_runtime(self) -> None:
        """Check playwright availability and Windows compatibility"""
        if not async_playwright:
            raise ScraperRuntimeError("playwright_not_available")
        
        # On Windows, we need to use sync Playwright or fix event loop
        if sys.platform == "win32":
            try:
                loop = asyncio.get_running_loop()
                loop_name = loop.__class__.__name__.lower()
                if "selector" in loop_name:
                    self.logger.warning(
                        "windows_selector_loop_detected",
                        message="Using selector event loop may cause subprocess issues. Consider using sync playwright or WSL."
                    )
            except RuntimeError:
                pass  # No running loop

    async def _create_stealth_context(self, browser: Any, proxy: str | None = None) -> Any:
        """Create browser context with anti-detection settings"""
        viewport = self._random_viewport()
        
        context = await browser.new_context(
            viewport=viewport,
            device_scale_factor=random.choice(DEVICE_SCALE_FACTORS),
            has_touch=random.choice([True, False]),
            locale=random.choice(LOCALES),
            timezone_id=random.choice(TIMEZONES),
            permissions=['geolocation'] if random.random() > 0.5 else [],
            proxy={"server": proxy} if proxy else None,
        )
        
        # Set extra headers
        await context.set_extra_http_headers({
            "User-Agent": self._random_ua(),
            "Accept-Language": random.choice(ACCEPT_LANGUAGES),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        })
        
        return context

    async def collect_job_listings(
        self, 
        search_url: str, 
        max_results: int, 
        proxy: str | None = None
    ) -> list[dict[str, Any]]:
        self._ensure_playwright_runtime()
        try:
            return await self._collect_with_playwright(search_url, max_results, proxy, listing_template=None, site_domain=None)
        except Exception as exc:
            error_text = self._exc_text(exc)
            self.logger.error("collect_job_listings_failed", search_url=search_url, error=error_text)
            raise ScraperCollectionError(f"collect_failed: {error_text}") from exc

    async def collect_job_listings_with_template(
        self,
        search_url: str,
        max_results: int,
        listing_template: dict[str, Any],
        site_domain: str,
        proxy: str | None = None,
    ) -> list[dict[str, Any]]:
        """Collect job listings using site-specific template"""
        self._ensure_playwright_runtime()
        try:
            return await self._collect_with_playwright(
                search_url, 
                max_results, 
                proxy, 
                listing_template, 
                site_domain
            )
        except Exception as exc:
            error_text = self._exc_text(exc)
            self.logger.error(
                "collect_job_listings_template_failed", 
                search_url=search_url, 
                error=error_text
            )
            raise ScraperCollectionError(f"collect_with_template_failed: {error_text}") from exc

    async def fetch_page_html(self, url: str, proxy: str | None = None) -> str:
        self._ensure_playwright_runtime()
        try:
            return await self._fetch_with_playwright(url, proxy)
        except Exception as exc:
            error_text = self._exc_text(exc)
            self.logger.error("fetch_page_html_failed", url=url, error=error_text)
            raise ScraperFetchError(f"fetch_failed: {error_text}") from exc

    async def _collect_with_playwright(
        self,
        search_url: str,
        max_results: int,
        proxy: str | None,
        listing_template: dict[str, Any] | None,
        site_domain: str | None = None,
    ) -> list[dict[str, Any]]:
        browser_proxy = {"server": proxy} if proxy else None
        parsed_search = urlparse(search_url)
        domain = site_domain or parsed_search.netloc.lower()
        is_gowork = "gowork.pl" in domain
        
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=False,
                proxy=browser_proxy,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-web-security',
                    '--disable-features=IsolateOrigins,site-per-process',
                    '--disable-site-isolation-trials',
                    '--disable-features=BlockInsecurePrivateNetworkRequests',
                    '--disable-features=OutOfBlinkCors',
                    '--disable-accelerated-2d-canvas',
                    '--disable-gpu',
                ]
            )
            
            context = await self._create_stealth_context(browser, proxy)
            page = await context.new_page()
            await self._inject_stealth_scripts(page)
            
            # Go to page
            wait_state = "domcontentloaded" if is_gowork else "networkidle"
            await page.goto(search_url, wait_until=wait_state, timeout=60000)
            
            # Random delay after load
            await self._random_delay(2, 4)
            
            # For GoWork - close modals BEFORE scrolling
            if is_gowork:
                self.logger.info("gowork_closing_modals_on_listing_page")
                
                # Wait for cookie banner (appears after 5-6 seconds)
                await self._random_delay(5, 6)
                await self._close_gowork_modals(page)
                
                # Wait for subscription modal (appears after another 2-3 seconds)
                await self._random_delay(2, 3)
                await self._close_gowork_modals(page)
                
                # Scroll to load more jobs
                await self._human_like_scroll(page, scrolls=3)
            else:
                # Random mouse movement for non-GoWork sites
                await self._random_mouse_movement(page)
                await self._dismiss_cookie_banners(page)
                await self._human_like_scroll(page, scrolls=3)
            
            # Handle pagination/load more
            next_selector = None
            if listing_template:
                next_selector = listing_template.get("next_page_selector")
            
            if next_selector:
                try:
                    load_more = await page.query_selector(next_selector)
                    if load_more:
                        await load_more.click(timeout=3000)
                        await self._random_delay(2, 4)
                        await self._human_like_scroll(page, scrolls=1)
                except Exception as exc:
                    self.logger.warning(
                        "listing_pagination_click_skipped",
                        selector=next_selector,
                        error=self._exc_text(exc),
                        search_url=search_url,
                    )
            
            # Extract job links
                        # Extract job links - берем только из основного блока вакансий
            # На GoWork основной блок имеет класс .g-job-item
                        # Extract job links
            listing_selector = ".g-job-item a[href*='/oferta/']"
            
            try:
                hrefs = await page.eval_on_selector_all(listing_selector, "els => els.map(e => e.href)")
                self.logger.info("=" * 60)
                self.logger.info("ALL_HREFS_FOUND", total=len(hrefs))
                
                # Выводим КАЖДУЮ ссылку по отдельности
                for i, href in enumerate(hrefs, 1):
                    self.logger.info(f"HREF_{i:02d}", url=href)
                
                # Фильтруем только Варшаву
                warsaw_hrefs = [h for h in hrefs if 'warszawa' in h.lower()]
                self.logger.info("WARSAW_ONLY", count=len(warsaw_hrefs))
                for i, href in enumerate(warsaw_hrefs, 1):
                    self.logger.info(f"WARSAW_HREF_{i:02d}", url=href)
                
                hrefs = warsaw_hrefs  # Используем только варшавские
                self.logger.info("=" * 60)
                
            except Exception as exc:
                self.logger.warning("listing_selector_extract_failed", error=self._exc_text(exc))
                hrefs = []
            
            # Fallback selectors
            fallback_selectors = [
                "a[href*='/oferta/praca/']",
                "a[href*='/oferta/']",
                "a[href*='/job/']",
                "a[href*='/praca/']",
                "a[href]",
            ]
            
            jobs = self._extract_listing_links(hrefs, max_results=max_results, site_domain=domain)
            self.logger.info("JOBS_EXTRACTED", count=len(jobs), from_hrefs=len(hrefs))
            
            if not jobs:
                for fallback_selector in fallback_selectors:
                    if fallback_selector == listing_selector:
                        continue
                    try:
                        fallback_hrefs = await page.eval_on_selector_all(fallback_selector, "els => els.map(e => e.href)")
                        self.logger.info("FALLBACK_ATTEMPT", selector=fallback_selector, count=len(fallback_hrefs))
                        fallback_jobs = self._extract_listing_links(fallback_hrefs, max_results=max_results, site_domain=domain)
                        if fallback_jobs:
                            self.logger.warning(
                                "listing_selector_fallback_used",
                                original_selector=listing_selector,
                                fallback_selector=fallback_selector,
                                extracted=len(fallback_jobs),
                                search_url=search_url,
                            )
                            jobs = fallback_jobs
                            break
                    except Exception:
                        continue
            
            self.logger.info("FINAL_JOBS_COUNT", count=len(jobs), max_results=max_results)
            for i, job in enumerate(jobs[:5]):
                self.logger.info(f"FINAL_JOB_{i+1}", url=job.get("url"))
            
            await browser.close()
            return jobs

    async def _fetch_with_playwright(self, url: str, proxy: str | None) -> str:
        browser_proxy = {"server": proxy} if proxy else None
        
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=False,
                proxy=browser_proxy,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                ]
            )
            
            context = await self._create_stealth_context(browser, proxy)
            page = await context.new_page()
            
            await self._inject_stealth_scripts(page)
            await page.goto(url, wait_until="networkidle", timeout=60000)
            await self._random_delay(1, 3)
            await self._dismiss_cookie_banners(page)
            await self._random_delay(1, 2)
            
            html = await page.content()
            await browser.close()
            return html

    def _extract_listing_links(self, hrefs: list[str], max_results: int, site_domain: str) -> list[dict[str, Any]]:
        seen: set[str] = set()
        jobs: list[dict[str, Any]] = []
        
        # ========== ЛОГ: сколько ссылок пришло ==========
        self.logger.info("EXTRACT_INPUT", hrefs_count=len(hrefs))

        for raw_href in hrefs:
            if len(jobs) >= max_results:
                break
                
            href = self._normalize_href(raw_href)
            if not href:
                continue
                
            if not self._is_likely_job_url(href, site_domain):
                continue
                
            # Clean URL by removing query parameters and fragments
            parsed = urlparse(href)
            clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, '', '', ''))
            
            # Extract unique job ID from URL for better deduplication
            # GoWork URL pattern: /oferta/hydraulik,2jz247k109ioIeBVQ2BRED,warszawa
            job_id = None
            if "gowork.pl" in site_domain:
                import re
                # Extract the unique ID between commas
                match = re.search(r'/oferta/[^,]+,[^,]+,[^,]+', parsed.path)
                if match:
                    job_id = match.group(0)  # Use the whole unique path as ID
                else:
                    job_id = clean_url
            else:
                job_id = clean_url
            
            # Skip if we've seen this job ID
            if job_id in seen:
                continue
                
            seen.add(job_id)
            jobs.append({"url": clean_url, "title": None, "company": None, "location": None})
            
            # ========== ЛОГ: сколько вышло ==========
            self.logger.info("EXTRACT_OUTPUT", jobs_count=len(jobs))
        return jobs

    def _normalize_href(self, href: str) -> str | None:
        if not href:
            return None
        cleaned = href.strip()
        if not cleaned or cleaned.startswith("javascript:") or cleaned.startswith("mailto:"):
            return None
        parsed = urlparse(cleaned)
        if parsed.scheme in {"http", "https"}:
            cleaned = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, ""))
        return cleaned

    def _is_likely_job_url(self, href: str, site_domain: str) -> bool:
        parsed = urlparse(href)
        if parsed.scheme not in {"http", "https"}:
            return False
        domain = parsed.netloc.lower()
        if site_domain and site_domain not in domain:
            return False

        path = parsed.path.lower()
        blocked_tokens = [
            "/konto", "/konto/", "/pomoc", "/help", "/o-nas", "/privacy",
            "/polityka", "/regulamin", "/faq", "/kontakt", "/message", "/obserwowane",
        ]
        if any(token in path for token in blocked_tokens):
            return False

        if "olx.pl" in domain:
            return "/oferta/praca/" in path or path.startswith("/oferta/")

        return "/oferta/" in path or "/job/" in path or "/praca/" in path

    def find_missing_selectors(self, html: str, template: dict[str, Any]) -> list[str]:
        missing: list[str] = []
        apply_selector = template.get("apply_button", {}).get("selector")
        if apply_selector and not self.selector_exists(html, apply_selector):
            missing.append("apply_button.selector")

        container = template.get("form", {}).get("container")
        if container and not self.selector_exists(html, container):
            missing.append("form.container")

        submit_selector = template.get("form", {}).get("submit_button", {}).get("selector")
        if submit_selector and not self.selector_exists(html, submit_selector):
            missing.append("form.submit_button.selector")

        for idx, field in enumerate(template.get("form", {}).get("fields", [])):
            selector = field.get("selector")
            if selector and not self.selector_exists(html, selector):
                missing.append(f"form.fields[{idx}].selector")
        return missing

    def selector_exists(self, html: str, selector: str) -> bool:
        selector = selector.strip()
        if not selector:
            return False

        for chunk in [s.strip() for s in selector.split(",") if s.strip()]:
            if chunk.startswith("#"):
                token = chunk[1:]
                if re.search(rf'id=["\']{re.escape(token)}["\']', html, re.IGNORECASE):
                    return True
            elif chunk.startswith("."):
                token = chunk[1:]
                if re.search(rf'class=["\'][^"\']*\b{re.escape(token)}\b', html, re.IGNORECASE):
                    return True
            elif chunk.startswith("[") and chunk.endswith("]"):
                raw = chunk[1:-1]
                key = raw.split("=")[0].strip()
                if re.search(rf"{re.escape(key)}=", html, re.IGNORECASE):
                    return True
            else:
                tag = re.split(r"[\s\[#.:]", chunk)[0]
                if tag and re.search(rf"<{re.escape(tag)}\b", html, re.IGNORECASE):
                    return True
        return False

    async def _resolve_apply_selector(self, page: Any, template_selector: str | None, url: str) -> str | None:
        if template_selector:
            try:
                if await page.locator(template_selector).first.count() > 0:
                    return template_selector
            except Exception:
                pass

        domain = urlparse(url).netloc.lower()
        if "olx.pl" not in domain:
            return template_selector

        olx_candidates = [
            "a[data-testid='job-ad-apply-form-btn']",
            "button[data-testid='job-ad-apply-form-btn']",
            "a[href*='/aplikuj/']",
            "a[data-cy='ad-contact-message']",
            "button:has-text('Aplikuj')",
            "a:has-text('Aplikuj')",
        ]
        for selector in olx_candidates:
            try:
                if await page.locator(selector).first.count() > 0:
                    return selector
            except Exception:
                continue
        return template_selector

    async def _resolve_submit_selector(self, page: Any, template_selector: str | None, url: str) -> str | None:
        if template_selector:
            try:
                if await page.locator(template_selector).first.count() > 0:
                    return template_selector
            except Exception:
                pass

        candidates = [
            "button[type='submit']",
            "button:has-text('Wysl')",
            "button:has-text('Wyślij')",
            "button:has-text('Submit')",
            "button:has-text('Send')",
            "a[data-testid*='submit']",
            "button[data-testid*='submit']",
        ]

        for candidate in candidates:
            try:
                if await page.locator(candidate).first.count() > 0:
                    return candidate
            except Exception:
                continue

        return template_selector

    async def _resolve_form_field_selector(self, page: Any, field_name: str, template_selector: str | None) -> str | None:
        if template_selector:
            try:
                if await page.locator(template_selector).first.count() > 0:
                    return template_selector
            except Exception:
                pass

        olx_field_fallbacks = {
            "message": [
                "textarea[name*='message']",
                "textarea[name*='opis']",
                "textarea[name*='text']",
                "textarea",
                "div[contenteditable='true']",
            ],
            "name": [
                "input[name*='name']",
                "input[name*='imie']",
                "input[name*='fname']",
                "#first_name",
                "#name",
            ],
            "email": [
                "input[name*='email']",
                "input[type='email']",
                "#email",
            ],
            "phone": [
                "input[name*='phone']",
                "input[name*='telefon']",
                "input[type='tel']",
                "#phone",
            ],
        }

        field_key = field_name.lower().strip()
        candidates = olx_field_fallbacks.get(field_key, [])
        for candidate in candidates:
            try:
                if await page.locator(candidate).first.count() > 0:
                    return candidate
            except Exception:
                continue

        return None

    async def _fill_form_fields(self, page: Any, template: dict[str, Any], user_data: dict[str, Any]) -> None:
        fields = template.get("form", {}).get("fields", [])
        for field in fields:
            field_name = field.get("name", "")
            template_selector = field.get("selector")
            
            actual_selector = await self._resolve_form_field_selector(page, field_name, template_selector)
            if not actual_selector:
                self.logger.warning(
                    "form_field_selector_not_found",
                    field_name=field_name,
                    template_selector=template_selector,
                )
                continue

            value = self._field_value(field_name, user_data)
            if value is None:
                continue

            try:
                field_type = str(field.get("type", "text")).lower()
                locator = page.locator(actual_selector).first
                if field_type == "checkbox":
                    await locator.check()
                elif field_type == "select":
                    await locator.select_option(str(value))
                elif field_type == "file":
                    if user_data.get("resume_path"):
                        await locator.set_input_files(user_data["resume_path"])
                else:
                    await locator.fill(str(value))
            except Exception as exc:
                self.logger.warning(
                    "form_field_fill_error",
                    field_name=field_name,
                    selector=actual_selector,
                    error=self._exc_text(exc),
                )

    def _field_value(self, field_name: str, user_data: dict[str, Any]) -> str | None:
        key = field_name.lower().strip()
        mapping = {
            "email": user_data.get("email"),
            "phone": user_data.get("phone"),
            "full_name": user_data.get("full_name"),
            "name": user_data.get("full_name"),
            "message": user_data.get("message") or f"Dzień dobry, nazywam się {user_data.get('full_name', '')}. Proszę o kontakt.",
            "resume": user_data.get("resume_url"),
        }
        return mapping.get(key)

    async def _verify_submission(self, page: Any, before_url: str) -> bool:
        confirmation_selectors = [
            "[data-qa='application-success']",
            "[data-testid='application-success']",
            ".application-success",
            ".success",
            ".alert-success",
        ]
        try:
            await self._random_delay(2, 3)
            current_url = page.url.lower()
            if "login" in current_url or "logowanie" in current_url:
                self.logger.warning("login_page_detected", url=page.url)
                return False
            if page.url != before_url:
                return True
            for selector in confirmation_selectors:
                if await page.locator(selector).count() > 0:
                    return True
            body = (await page.content()).lower()
            markers = ["dziekujemy", "dziękujemy", "aplikacja", "wysl", "thank you", "application sent", "success"]
            return any(marker in body for marker in markers)
        except Exception:
            return False

    async def apply_to_job(
        self,
        url: str,
        template: dict[str, Any],
        user_data: dict[str, Any],
        captcha_service: CaptchaService,
        stop_on_captcha: bool,
        proxy: str | None = None,
    ) -> dict[str, Any]:
        self._ensure_playwright_runtime()
        if not user_data.get("email"):
            return {"status": "failed", "error": "missing_user_email", "captcha_encountered": False}

        browser = None
        
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(
                    headless=False,
                    proxy={"server": proxy} if proxy else None,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-dev-shm-usage',
                        '--no-sandbox',
                        '--disable-setuid-sandbox',
                        '--disable-features=IsolateOrigins,site-per-process',
                        '--disable-site-isolation-trials',
                        '--disable-features=BlockInsecurePrivateNetworkRequests',
                        '--disable-features=OutOfBlinkCors',
                        '--disable-accelerated-2d-canvas',
                        '--disable-gpu',
                        '--disable-web-security',
                        '--disable-features=VizDisplayCompositor',
                        '--disable-background-timer-throttling',
                        '--disable-backgrounding-occluded-windows',
                        '--disable-renderer-backgrounding',
                    ]
                )
                
                context = await self._create_stealth_context(browser, proxy)
                site_service = self.site_registry.for_url(url)

                if site_service:
                    await site_service.prepare_context(context=context, url=url, user_data=user_data, logger=self.logger)

                page = await context.new_page()
                await self._inject_stealth_scripts(page)
                
                # Navigate to job page
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await self._random_delay(2, 4)
                await self._dismiss_cookie_banners(page)

                if site_service:
                    specialized_result = await site_service.apply(
                        page=page,
                        url=url,
                        template=template,
                        user_data=user_data,
                        logger=self.logger,
                        exc_text=self._exc_text,
                    )
                    if specialized_result is not None:
                        await browser.close()
                        return specialized_result

                # Generic apply flow if no site-specific handler
                html = await page.content()
                solved, captcha_error, token = await captcha_service.solve_if_needed(html, url)
                if not solved:
                    await browser.close()
                    if stop_on_captcha:
                        return {"status": "failed", "error": "captcha_stop_requested", "captcha_encountered": True}
                    return {"status": "failed", "error": captcha_error or "captcha_not_solved", "captcha_encountered": True}

                if token:
                    await page.evaluate(
                        """
                        (captchaToken) => {
                            const el = document.getElementById('g-recaptcha-response');
                            if (el) { el.value = captchaToken; el.innerHTML = captchaToken; }
                        }
                        """,
                        token,
                    )

                apply_selector = template.get("apply_button", {}).get("selector")
                resolved_apply_selector = await self._resolve_apply_selector(page, apply_selector, url)
                if resolved_apply_selector:
                    await self._dismiss_cookie_banners(page)
                    apply_button = page.locator(resolved_apply_selector).first
                    if await apply_button.count() > 0:
                        await apply_button.click(timeout=8000)
                        await self._random_delay(0.8, 1.5)
                        try:
                            await page.wait_for_load_state("domcontentloaded", timeout=5000)
                        except Exception:
                            pass

                current_html = await self._safe_page_content(page)
                broken = self.find_missing_selectors(current_html, template) if current_html else []
                
                if "apply_button.selector" in broken and resolved_apply_selector and resolved_apply_selector != apply_selector:
                    broken = [item for item in broken if item != "apply_button.selector"]
                
                broken = [item for item in broken if not item.startswith("form.container")]
                
                if broken:
                    self.logger.warning(
                        "template_has_broken_selectors_but_continuing",
                        broken_fields=broken,
                        url=url,
                    )

                await self._fill_form_fields(page, template, user_data)
                
                template_submit_selector = template.get("form", {}).get("submit_button", {}).get("selector")
                actual_submit_selector = await self._resolve_submit_selector(page, template_submit_selector, url)
                
                if not actual_submit_selector:
                    self.logger.warning("submit_selector_not_found", url=url, template_selector=template_submit_selector)
                    await browser.close()
                    return {"status": "failed", "error": "missing_submit_selector", "captcha_encountered": False}

                before_url = page.url
                await self._dismiss_cookie_banners(page)
                try:
                    await page.locator(actual_submit_selector).first.click(timeout=10000)
                except Exception as exc:
                    self.logger.warning(
                        "submit_button_click_failed",
                        selector=actual_submit_selector,
                        error=self._exc_text(exc),
                    )
                    await browser.close()
                    return {"status": "failed", "error": f"submit_click_failed: {self._exc_text(exc)[:50]}", "captcha_encountered": False}

                sent = await self._verify_submission(page, before_url)
                current_url = page.url.lower()
                await browser.close()
                
                if sent:
                    return {"status": "sent", "error": None, "captcha_encountered": False}
                if "login" in current_url or "logowanie" in current_url:
                    return {"status": "failed", "error": "login_required", "captcha_encountered": False}
                return {"status": "failed", "error": "submission_not_confirmed", "captcha_encountered": False}
                
        except Exception as exc:
            error_text = self._exc_text(exc)
            self.logger.error("apply_to_job_failed", url=url, error=error_text)
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass
            raise ApplicationSubmissionError(f"apply_failed: {error_text}") from exc

    async def _safe_page_content(self, page: Any) -> str:
        try:
            return await page.content()
        except Exception:
            return ""

    async def site_backoff(self, retry: int) -> None:
        """Exponential backoff for retries"""
        delay = min(300, 2 ** retry * 2)
        self.logger.info("site_backoff", retry=retry, delay_seconds=delay)
        await asyncio.sleep(delay)

    async def _is_page_loaded(self, page: Any) -> bool:
        """Check if page is properly loaded with content"""
        try:
            body = await page.text_content('body')
            if not body or len(body.strip()) < 50:
                return False
            
            html = await page.content()
            if "gowork.pl" in page.url:
                if "oferta" in html or "praca" in html or "g-job-item" in html:
                    return True
                title = await page.title()
                if title and len(title) > 5:
                    return True
            else:
                if len(html) > 500:
                    return True
            
            return False
        except Exception:
            return False


class ScraperError(Exception):
    pass


class ScraperCollectionError(ScraperError):
    pass


class ScraperFetchError(ScraperError):
    pass


class ApplicationSubmissionError(ScraperError):
    pass


class ScraperRuntimeError(ScraperError):
    pass
from __future__ import annotations

import asyncio
import random
import re
import os
import httpx
from urllib.parse import urlparse
from pathlib import Path
from typing import Any

try:
    from playwright_recaptcha import recaptchav3
except Exception:
    recaptchav3 = None

from app.sites.base import BaseSiteService


class GoWorkSiteService(BaseSiteService):
    name = "gowork"
    domains = ("gowork.pl",)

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
        if not profession_raw:
            return "https://www.gowork.pl/praca/"

        profession_key = slugify(profession_raw)
        profession_slug = profession_translations.get(profession_key, profession_key)
        if not profession_slug:
            return "https://www.gowork.pl/praca/"

        if not location_raw:
            return f"https://www.gowork.pl/praca/{profession_slug}/"

        city_slug = slugify(location_raw)
        if not city_slug:
            logger.warning("gowork_city_slug_fallback", location=location_raw)
            return f"https://www.gowork.pl/praca/{profession_slug}/"
        return f"https://www.gowork.pl/praca/{profession_slug};st/{city_slug};l"

    def search_listing_template(self) -> dict[str, Any] | None:
        return {
        # Находим ВСЕ ссылки на вакансии (и внутренние, и внешние)
        "listing_link_selector": "a[href*='/oferta'], a[href*='/oferta-zewnetrzna']",
        "next_page_selector": "a[rel='next'], button:has-text('Następna'), button:has-text('Więcej')",
    }

    async def _close_cookie_banner(self, page: Any, logger: Any) -> None:
        """Close cookie banner on GoWork with specific Cybot selectors"""
        
        cookie_selectors = [
            "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
            "button#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
            "button:has-text('Zezwól na wszystkie')",
            "button:has-text('Akceptuj')",
            "button:has-text('Akceptuję')",
            "button:has-text('Zaakceptuj')",
            "button:has-text('Accept all')",
            "#onetrust-accept-btn-handler",
            "button[aria-label='Zamknij']",
            ".cookie__button",
            ".cookie-accept",
        ]
        
        for selector in cookie_selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    await locator.click(timeout=3000)
                    await page.wait_for_timeout(1000)
                    logger.info("gowork_cookie_banner_closed", selector=selector)
                    return
            except Exception:
                continue
        
        try:
            cybot_dialog = page.locator("#CybotCookiebotDialog")
            if await cybot_dialog.count() > 0:
                allow_button = cybot_dialog.get_by_text("Zezwól na wszystkie")
                if await allow_button.count() > 0:
                    await allow_button.click(timeout=3000)
                    await page.wait_for_timeout(1000)
                    logger.info("gowork_cookie_banner_closed_by_text")
                    return
        except Exception:
            pass

    async def _close_subscription_modal(self, page: Any, logger: Any) -> bool:
        """Close the subscription modal that appears after page load"""
        
        close_selectors = [
            "button.g-modal__close-modal-button",
            "button[class*='g-modal__close']",
            "button.g-button.transparent.width-fit-content.bordered",
            "button:has-text('×')",
            "button[aria-label='Zamknij']",
            "button[aria-label='Close']",
            ".modal__close",
            "[data-testid='modal-close']",
        ]
        
        for selector in close_selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    await locator.click(timeout=3000)
                    await page.wait_for_timeout(500)
                    logger.info("gowork_subscription_modal_closed", selector=selector)
                    return True
            except Exception:
                continue
        
        try:
            close_button = page.locator("button.g-modal__close-modal-button svg").locator("..")
            if await close_button.count() > 0:
                await close_button.click(timeout=3000)
                await page.wait_for_timeout(500)
                logger.info("gowork_subscription_modal_closed_by_svg")
                return True
        except Exception:
            pass
        
        try:
            overlay = page.locator(".g-modal__overlay, .modal-overlay, [class*='modal'] + div").first
            if await overlay.count() > 0 and await overlay.is_visible():
                await overlay.click(timeout=3000)
                await page.wait_for_timeout(500)
                logger.info("gowork_subscription_modal_closed_by_overlay")
                return True
        except Exception:
            pass
        
        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(500)
            logger.info("gowork_subscription_modal_closed_by_escape")
            return True
        except Exception:
            pass
        
        return False

    async def _solve_recaptcha_via_anticaptcha(
        self,
        sitekey: str,
        pageurl: str,
        logger: Any,
        action: str = "form",
        min_score: float = 0.3,
    ) -> str | None:
        """
        Solve reCAPTCHA v3 using Anti-Captcha API
        Документация: https://anti-captcha.com/ru/apion
        """
        api_key = os.getenv("ANTICAPTCHA_API_KEY")
        if not api_key:
            logger.warning("ANTICAPTCHA_API_KEY_NOT_SET")
            return None

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                # Step 1: Создаем задачу
                logger.info(
                    "ANTICAPTCHA_CREATING_TASK",
                    sitekey=sitekey,
                    action=action,
                    min_score=min_score,
                    pageurl=pageurl,
                )

                response = await client.post(
                    "https://api.anti-captcha.com/createTask",
                    json={
                        "clientKey": api_key,
                        "task": {
                            "type": "RecaptchaV3TaskProxyless",
                            "websiteURL": pageurl,
                            "websiteKey": sitekey,
                            "pageAction": "form",
                            "minScore": min_score,
                            "isEnterprise": False,  # GoWork использует обычную, не Enterprise
                        },
                    },
                )

                result = response.json()
                logger.info("ANTICAPTCHA_CREATE_RESPONSE", response=result)

                if result.get("errorId") != 0:
                    logger.warning(
                        "ANTICAPTCHA_ERROR",
                        error_code=result.get("errorCode"),
                        error_description=result.get("errorDescription"),
                    )
                    return None

                task_id = result.get("taskId")
                logger.info("ANTICAPTCHA_TASK_CREATED", task_id=task_id)

                # Step 2: Ждем результат (макс 60 секунд)
                for attempt in range(30):
                    await asyncio.sleep(2)

                    response = await client.post(
                        "https://api.anti-captcha.com/getTaskResult",
                        json={"clientKey": api_key, "taskId": task_id},
                    )
                    result = response.json()

                    if result.get("status") == "ready":
                        token = result.get("solution", {}).get("gRecaptchaResponse")
                        if token:
                            logger.info(
                                "ANTICAPTCHA_SOLVED",
                                token_length=len(token),
                                cost=result.get("cost"),
                                solve_count=result.get("solveCount"),
                                attempts=attempt + 1,
                            )
                            return token

                    if result.get("errorId") != 0:
                        logger.warning(
                            "ANTICAPTCHA_TASK_ERROR", error=result.get("errorDescription")
                        )
                        return None

                logger.warning("ANTICAPTCHA_TIMEOUT", task_id=task_id)
                return None

        except Exception as e:
            logger.error("ANTICAPTCHA_EXCEPTION", error=str(e))
            return None

    async def _handle_all_modals(self, page: Any, logger: Any) -> None:
        """Handle all modals that might appear on GoWork"""
        await self._close_cookie_banner(page, logger)
        await page.wait_for_timeout(1000)
        await self._close_subscription_modal(page, logger)
        await page.wait_for_timeout(1000)

    async def _is_origin_trial_challenge(self, page: Any) -> bool:
        """Detect Origin-Trial anti-bot protection"""
        try:
            html = await page.content()
            
            if "origin-trial" in html.lower():
                content_blocked = await self._is_content_blocked(page)
                if content_blocked:
                    return True
                    
            antibot_indicators = [
                "origin-trial",
                "challenge-platform",
                "cf-challenge",
                "just a moment",
                "verify you are human",
                "attention required",
            ]
            
            html_lower = html.lower()
            for indicator in antibot_indicators:
                if indicator in html_lower:
                    return True
                    
            return False
        except Exception:
            return False

    async def _is_content_blocked(self, page: Any) -> bool:
        """Check if job content is blocked by anti-bot"""
        try:
            content_selectors = [
                "div.g-job-item",
                "a[href*='/oferta/']",
                "section[class*='job']",
                "[class*='offer-content']",
            ]
            
            for selector in content_selectors:
                count = await page.locator(selector).count()
                if count > 0:
                    return False
                    
            return True
        except Exception:
            return True

    async def _wait_for_antibot_bypass(self, page: Any, logger: Any, max_retries: int = 3) -> bool:
        """Wait for anti-bot protection to clear with retries"""
        for attempt in range(max_retries):
            if not await self._is_origin_trial_challenge(page):
                logger.info("antibot_bypassed", attempt=attempt + 1)
                return True
                
            logger.warning("antibot_still_present", attempt=attempt + 1, max_retries=max_retries)
            
            wait_time = 2 ** attempt * 5
            await page.wait_for_timeout(wait_time * 1000)
            
            if attempt < max_retries - 1:
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(3000)
                
        return False

    async def _debug_page_structure(self, page: Any, logger: Any) -> None:
        """Debug page structure to find why button is not found"""
        try:
            current_url = page.url
            logger.info("DEBUG_CURRENT_URL", url=current_url)
            
            title = await page.title()
            logger.info("DEBUG_PAGE_TITLE", title=title)
            
            frames = page.frames
            logger.info("DEBUG_FRAMES_COUNT", count=len(frames))
            
            apply_box = await page.locator(".g-apply-buttons-box").count()
            logger.info("DEBUG_APPLY_BOX_COUNT", count=apply_box)
            
            buttons = await page.evaluate("""
                () => {
                    const results = [];
                    const allElements = document.querySelectorAll('*');
                    for (const el of allElements) {
                        const text = (el.innerText || el.textContent || '').trim();
                        if (text.includes('Aplikuj') && text.length < 50) {
                            results.push({
                                tag: el.tagName,
                                class: el.className,
                                id: el.id,
                                text: text,
                                visible: el.offsetParent !== null
                            });
                        }
                    }
                    return results;
                }
            """)
            logger.info("DEBUG_BUTTONS_WITH_APLIKUJ", buttons=buttons[:5])
            
            specific_button = await page.locator("button[data-testid='first-application-button']").count()
            logger.info("DEBUG_SPECIFIC_BUTTON", count=specific_button)
            
            await page.screenshot(path="debug_page.png")
            logger.info("DEBUG_SCREENSHOT_SAVED", path="debug_page.png")
            
        except Exception as e:
            logger.error("DEBUG_FAILED", error=str(e))

    async def random_delay(self, page: Any, min_ms: int = 800, max_ms: int = 2500) -> None:
        await page.wait_for_timeout(random.randint(min_ms, max_ms))

    async def human_move_to(self, page: Any, selector: str) -> bool:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0 or not await locator.is_visible():
                return False
            box = await locator.bounding_box()
            if not box:
                return False

            target_x = box["x"] + (box["width"] / 2)
            target_y = box["y"] + (box["height"] / 2)
            start_x = max(1, int(target_x + random.randint(-220, 220)))
            start_y = max(1, int(target_y + random.randint(-180, 180)))
            await page.mouse.move(start_x, start_y)

            steps = random.randint(18, 34)
            ctrl_x = (start_x + target_x) / 2 + random.randint(-80, 80)
            ctrl_y = (start_y + target_y) / 2 + random.randint(-60, 60)

            for step in range(1, steps + 1):
                t = step / steps
                x = (1 - t) * (1 - t) * start_x + 2 * (1 - t) * t * ctrl_x + t * t * target_x
                y = (1 - t) * (1 - t) * start_y + 2 * (1 - t) * t * ctrl_y + t * t * target_y
                await page.mouse.move(x, y)
                await page.wait_for_timeout(random.randint(8, 28))
            return True
        except Exception:
            return False

    async def human_type(self, page: Any, selector: str, text: str) -> bool:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0 or not await locator.is_visible():
                return False
            await self.human_move_to(page, selector)
            await locator.click()
            await page.wait_for_timeout(random.randint(80, 220))
            await locator.fill("")

            for idx, ch in enumerate(text):
                if await self._maybe_typo(page, ch):
                    await page.wait_for_timeout(random.randint(60, 180))
                await page.keyboard.type(ch)
                await page.wait_for_timeout(random.randint(30, 200))
                if random.random() < 0.12:
                    await page.wait_for_timeout(random.randint(250, 750))
                if idx > 0 and idx == len(text) // 2 and random.random() < 0.35:
                    await page.wait_for_timeout(random.randint(400, 900))
                if random.random() < 0.18:
                    await self.random_scroll(page)
            return True
        except Exception:
            return False

    async def random_scroll(self, page: Any) -> None:
        try:
            for _ in range(random.randint(1, 3)):
                distance = random.randint(120, 520)
                direction = -1 if random.random() < 0.28 else 1
                await page.mouse.wheel(0, distance * direction)
                await page.wait_for_timeout(random.randint(200, 600))
        except Exception:
            pass

    async def _maybe_typo(self, page: Any, intended_char: str) -> bool:
        if len(intended_char) != 1:
            return False
        if intended_char.isspace():
            return False
        if random.random() > random.uniform(0.05, 0.10):
            return False

        alphabet = "abcdefghijklmnopqrstuvwxyz"
        wrong_char = random.choice(alphabet)
        if wrong_char == intended_char.lower():
            wrong_char = random.choice("zxqjkv")

        try:
            await page.keyboard.type(wrong_char)
            await page.wait_for_timeout(random.randint(120, 320))
            await page.keyboard.press("Backspace")
            await page.wait_for_timeout(random.randint(80, 220))
            return True
        except Exception:
            return False

    async def _resolve_visible_selector(self, page: Any, selectors: list[str]) -> str | None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    return selector
            except Exception:
                continue
        return None

    async def _extract_runtime_sitekey(self, page: Any) -> str | None:
        try:
            sitekey = await page.evaluate(
                """
                () => {
                    try {
                        const withAttr = document.querySelector('[data-sitekey]');
                        if (withAttr) {
                            const key = withAttr.getAttribute('data-sitekey');
                            if (key) return key;
                        }

                        if (window.__grecaptcha_instances && window.__grecaptcha_instances[0]) {
                            const inst = window.__grecaptcha_instances[0];
                            if (inst.sitekey) return inst.sitekey;
                        }

                        const cfg = window.___grecaptcha_cfg;
                        if (cfg && cfg.clients) {
                            for (const client of Object.values(cfg.clients)) {
                                if (!client || typeof client !== 'object') continue;
                                const stack = [client];
                                while (stack.length) {
                                    const obj = stack.pop();
                                    if (!obj || typeof obj !== 'object') continue;
                                    if (obj.sitekey && typeof obj.sitekey === 'string') {
                                        return obj.sitekey;
                                    }
                                    for (const value of Object.values(obj)) {
                                        if (value && typeof value === 'object') {
                                            stack.push(value);
                                        }
                                    }
                                }
                            }
                        }
                    } catch (e) {
                        return null;
                    }
                    return null;
                }
                """
            )
            return sitekey if isinstance(sitekey, str) and sitekey.strip() else None
        except Exception:
            return None

    async def _fill_fields_human_like(
        self,
        page: Any,
        logger: Any,
        fields: list[dict[str, Any]],
        allow_partial_submit: bool = False,
    ) -> tuple[set[str], set[str]]:
        ordered_fields = list(fields)
        random.shuffle(ordered_fields)

        intentionally_skipped: set[str] = set()
        if allow_partial_submit and len(ordered_fields) >= 3 and random.random() < 0.28:
            candidates = [f["name"] for f in ordered_fields if f.get("required", True)]
            if candidates:
                intentionally_skipped.add(random.choice(candidates))
                logger.info("PARTIAL_FILL_MODE_ENABLED", skipped_fields=list(intentionally_skipped))

        filled: set[str] = set()
        tab_navigation_mode = random.random() < 0.45
        logger.info("FIELD_FILL_ORDER", order=[f["name"] for f in ordered_fields], tab_mode=tab_navigation_mode)

        for idx, field in enumerate(ordered_fields):
            field_name = field["name"]
            value = str(field.get("value") or "")
            if not value:
                continue
            if field_name in intentionally_skipped:
                continue

            selector = await self._resolve_visible_selector(page, field["selectors"])
            if not selector:
                logger.warning("FIELD_SELECTOR_NOT_FOUND", field=field_name)
                continue

            if tab_navigation_mode and idx > 0:
                tab_presses = random.randint(1, 2)
                for _ in range(tab_presses):
                    await page.keyboard.press("Tab")
                    await self.random_delay(page, 120, 520)

            typed = await self.human_type(page, selector, value)
            if typed:
                filled.add(field_name)
                logger.info("FIELD_FILLED_HUMAN", field=field_name, selector=selector)
                await self.random_delay(page, 500, 1600)
                if random.random() < 0.35:
                    await self.random_scroll(page)

        # Simulate quick proofreading adjustment.
        if filled:
            await self.random_delay(page, 1000, 3000)
            revisit = random.choice(list(filled))
            revisit_field = next((f for f in fields if f["name"] == revisit), None)
            if revisit_field:
                selector = await self._resolve_visible_selector(page, revisit_field["selectors"])
                if selector:
                    try:
                        locator = page.locator(selector).first
                        await self.human_move_to(page, selector)
                        await locator.click()
                        await page.wait_for_timeout(random.randint(120, 350))
                        await page.keyboard.press("End")
                        await page.wait_for_timeout(random.randint(80, 180))
                        await page.keyboard.type("x")
                        await page.wait_for_timeout(random.randint(120, 260))
                        await page.keyboard.press("Backspace")
                        logger.info("FIELD_RECHECK_SIMULATED", field=revisit)
                    except Exception as recheck_exc:
                        logger.warning("FIELD_RECHECK_FAILED", field=revisit, error=str(recheck_exc))

        return filled, intentionally_skipped

    async def _detect_missing_required_fields(self, page: Any, field_map: dict[str, dict[str, Any]]) -> list[str]:
        missing: set[str] = set()
        text = ""
        try:
            text = (await page.evaluate("() => (document.body && document.body.innerText) ? document.body.innerText : ''")).lower()
        except Exception:
            text = ""

        if "nazwisk" in text and ("wymag" in text or "required" in text):
            missing.add("last_name")
        if "imi" in text and ("wymag" in text or "required" in text):
            missing.add("first_name")
        if "e-mail" in text and ("wymag" in text or "required" in text):
            missing.add("email")

        for field_name, field in field_map.items():
            selector = await self._resolve_visible_selector(page, field["selectors"])
            if not selector:
                continue
            try:
                value_len = await page.locator(selector).first.evaluate(
                    "el => (el && typeof el.value === 'string') ? el.value.trim().length : 0"
                )
                if value_len == 0:
                    missing.add(field_name)
            except Exception:
                continue

        return list(missing)

    async def _click_submit_once(self, page: Any, logger: Any, submit_selectors: list[str]) -> tuple[bool, str | None]:
        for selector in submit_selectors:
            try:
                submit_btn = page.locator(selector).first
                if await submit_btn.count() > 0 and await submit_btn.is_visible():
                    await submit_btn.scroll_into_view_if_needed()
                    await self.human_move_to(page, selector)
                    await self.random_delay(page, 2000, 4000)
                    before_submit_url = page.url
                    try:
                        async with page.expect_response(
                            lambda response: (
                                "/portal-api/v1/send-application" in response.url.lower()
                            ),
                            timeout=10000,
                        ) as response_info:
                            await submit_btn.click()
                        response = await response_info.value
                        logger.info("SUBMIT_RESPONSE", status=response.status, url=response.url)
                        try:
                            response_body = await response.text()
                            logger.info("SUBMIT_RESPONSE_BODY", body=response_body[:1000])
                        except Exception as body_exc:
                            logger.warning("SUBMIT_RESPONSE_BODY_READ_FAILED", error=str(body_exc))
                    except Exception as response_exc:
                        logger.warning("SUBMIT_RESPONSE_CAPTURE_FAILED", error=str(response_exc))
                        await submit_btn.click()
                    logger.info("CLICKED_SUBMIT_BUTTON", selector=selector)
                    await self.random_delay(page, 900, 1900)
                    return True, before_submit_url
            except Exception as submit_exc:
                logger.warning("SUBMIT_SELECTOR_FAILED", selector=selector, error=str(submit_exc))

        try:
            before_submit_url = page.url
            result = await page.evaluate(
                """
                () => {
                    const btn = document.querySelector('button[type="submit"], button');
                    if (!btn) {
                        return false;
                    }
                    btn.click();
                    return true;
                }
                """
            )
            if result:
                logger.info("CLICKED_SUBMIT_BUTTON_VIA_JAVASCRIPT")
                try:
                    response = await page.wait_for_response(
                        lambda r: (
                            "/portal-api/v1/send-application" in r.url.lower()
                        ),
                        timeout=10000,
                    )
                    logger.info("SUBMIT_RESPONSE", status=response.status, url=response.url)
                    try:
                        response_body = await response.text()
                        logger.info("SUBMIT_RESPONSE_BODY", body=response_body[:1000])
                    except Exception as body_exc:
                        logger.warning("SUBMIT_RESPONSE_BODY_READ_FAILED", error=str(body_exc))
                except Exception as response_exc:
                    logger.warning("SUBMIT_RESPONSE_CAPTURE_FAILED", error=str(response_exc))
                await self.random_delay(page, 900, 1900)
                return True, before_submit_url
        except Exception as js_exc:
            logger.warning("JS_SUBMIT_FAILED", error=str(js_exc))

        return False, None

    async def _submit_with_possible_retry(
        self,
        page: Any,
        logger: Any,
        submit_selectors: list[str],
        field_map: dict[str, dict[str, Any]],
        intentionally_skipped: set[str],
    ) -> tuple[bool, str | None]:
        clicked, before_submit_url = await self._click_submit_once(page, logger, submit_selectors)
        if not clicked:
            return False, None

        await self.random_delay(page, 1200, 2600)

        if intentionally_skipped:
            missing_fields = await self._detect_missing_required_fields(page, field_map)
            if not missing_fields:
                missing_fields = list(intentionally_skipped)
            missing_fields = [name for name in missing_fields if name in field_map]

            if missing_fields:
                logger.info("SUBMIT_RETRY_AFTER_VALIDATION", missing_fields=missing_fields)
                missing_payload = [field_map[name] for name in missing_fields]
                await self._fill_fields_human_like(page, logger, missing_payload, allow_partial_submit=False)
                await self.random_delay(page, 1000, 2600)
                clicked, before_submit_url = await self._click_submit_once(page, logger, submit_selectors)

        return clicked, before_submit_url
    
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
        
        # ========== ВРЕМЕННОЕ РЕШЕНИЕ - ПРЯМОЙ ПУТЬ К CV ==========
        import os
        # Принудительно устанавливаем путь к CV для теста
        if not user_data.get("resume_path") and not user_data.get("cv_path"):
            test_cv_path = r"C:\Users\user\Desktop\scaper\test_cv.pdf"
            if os.path.exists(test_cv_path):
                user_data["resume_path"] = test_cv_path
                logger.info("🔧 TEMP: SET CV PATH DIRECTLY", path=test_cv_path)
            else:
                # Пробуем относительный путь
                if os.path.exists("test_cv.pdf"):
                    user_data["resume_path"] = os.path.abspath("test_cv.pdf")
                    logger.info("🔧 TEMP: SET RELATIVE CV PATH", path=user_data["resume_path"])
                else:
                    # Создаем тестовый CV если его нет
                    with open("test_cv.pdf", "w") as f:
                        f.write("Test CV for debugging")
                    user_data["resume_path"] = os.path.abspath("test_cv.pdf")
                    logger.info("🔧 TEMP: CREATED AND SET CV PATH", path=user_data["resume_path"])
        # ========== КОНЕЦ ВРЕМЕННОГО РЕШЕНИЯ ==========
        
        first_name, last_name = self._split_name(str(user_data.get("full_name") or ""))
        email = str(user_data.get("email") or "").strip()
        resume_path = self._resolve_resume_path(user_data)
        
        # Логируем для отладки
        logger.info("=" * 60)
        logger.info("CV_DEBUG", 
                    resume_path=resume_path,
                    resume_path_exists=os.path.exists(resume_path) if resume_path else False,
                    user_data_keys=list(user_data.keys()),
                    cv_path=user_data.get("cv_path"),
                    resume_path_from_user=user_data.get("resume_path"))

        if not email:
            return {"status": "failed", "error": "missing_user_email", "captcha_encountered": False}
        if not first_name:
            first_name = "User"
        if not last_name:
            last_name = "Candidate"

        try:
            logger.info("=" * 60)
            logger.info("STARTING_APPLY_FOR_JOB", url=url)
            
            await page.wait_for_load_state("domcontentloaded", timeout=15000)
            await self.random_delay(page)
            await self.random_scroll(page)
            
            await self._debug_page_structure(page, logger)
            
            # Check if we can see the apply button
            apply_button_exists = await page.locator("button[data-testid='first-application-button'], button.g-button.primary:has-text('Aplikuj')").count() > 0
            
            if apply_button_exists:
                logger.info("APPLY_BUTTON_VISIBLE, SKIPPING_ANTIBOT_CHECK")
            else:
                if await self._is_origin_trial_challenge(page):
                    logger.warning("gowork_origin_trial_detected_on_job", url=url)
                    bypassed = await self._wait_for_antibot_bypass(page, logger)
                    if not bypassed:
                        return {
                            "status": "failed", 
                            "error": "antibot_challenge", 
                            "captcha_encountered": True,
                            "requires_manual": True
                        }
            
            if str(os.getenv("GOWORK_DEBUG", "")).strip().lower() == "true":
                logger.info("GOWORK_DEBUG_PAUSE_BEFORE_APPLY")
                input("Debug mode: Press Enter to continue after manual inspection...")

            # Click apply button
            apply_clicked = False
            
            try:
                apply_btn = page.locator("button[data-testid='first-application-button']").first
                if await apply_btn.count() > 0:
                    logger.info("FOUND_BUTTON_BY_TESTID")
                    await apply_btn.scroll_into_view_if_needed()
                    await self.human_move_to(page, "button[data-testid='first-application-button']")
                    await self.random_delay(page)
                    await apply_btn.click()
                    apply_clicked = True
                    logger.info("CLICKED_BUTTON_BY_TESTID")
            except Exception as e:
                logger.warning("TESTID_CLICK_FAILED", error=str(e))
            
            if not apply_clicked:
                try:
                    apply_btn = page.locator("button.g-button.primary:has-text('Aplikuj')").first
                    if await apply_btn.count() > 0:
                        logger.info("FOUND_BUTTON_BY_CLASS")
                        await apply_btn.scroll_into_view_if_needed()
                        await self.human_move_to(page, "button.g-button.primary:has-text('Aplikuj')")
                        await self.random_delay(page)
                        await apply_btn.click()
                        apply_clicked = True
                        logger.info("CLICKED_BUTTON_BY_CLASS")
                except Exception as e:
                    logger.warning("CLASS_CLICK_FAILED", error=str(e))
            
            if not apply_clicked:
                logger.error("COULD_NOT_FIND_APPLY_BUTTON", url=url)
                return {"status": "failed", "error": "apply_button_not_found", "captcha_encountered": False}

            logger.info("APPLY_BUTTON_CLICKED, WAITING FOR MODAL")
            await self.random_delay(page)
            await self.random_scroll(page)

            # ========== ANTI-CAPTCHA INITIALIZATION ==========
            captcha_token: str | None = None
            sitekey: str = "6LeQ42QUAAAAAK9E42JKNitYh_obxJt6V1ehL8j6"
            detected_action: str = "form"
            logger.info("ANTICAPTCHA_INITIALIZATION_STARTED", sitekey=sitekey)
            
            # Look for "Apply without account" button
            try:
                no_account_selectors = [
                    "button:has-text('Apply without an account')",
                    "button:has-text('Aplikuj bez konta')",
                    "button.g-button.link.width-fit-content.padding.bordered",
                    "button[class*='without-account']",
                ]
                for selector in no_account_selectors:
                    no_account = page.locator(selector).first
                    if await no_account.count() > 0 and await no_account.is_visible():
                        await self.human_move_to(page, selector)
                        await self.random_delay(page)
                        await no_account.click()
                        logger.info("CLICKED_NO_ACCOUNT_BUTTON", selector=selector)
                        await self.random_delay(page)
                        break
            except Exception as e:
                logger.info("NO_ACCOUNT_BUTTON_NOT_FOUND", error=str(e))
            
            # Wait for form to appear
            await self.random_delay(page)
            await self.random_scroll(page)
            
            # Log all input fields for debugging
            try:
                all_inputs = await page.evaluate("""
                    () => {
                        const inputs = Array.from(document.querySelectorAll('input, textarea, select'));
                        return inputs.map(i => ({
                            type: i.type,
                            name: i.name,
                            placeholder: i.placeholder,
                            class: i.className,
                            visible: i.offsetParent !== null
                        }));
                    }
                """)
                logger.info("ALL_INPUT_FIELDS", inputs=all_inputs[:15])
            except Exception as e:
                logger.warning("INPUT_LOGGING_FAILED", error=str(e))
            
            field_definitions: list[dict[str, Any]] = [
                {
                    "name": "first_name",
                    "value": first_name,
                    "required": True,
                    "selectors": [
                        "input[placeholder='Name']",
                        "input[name*='name' i]",
                        "input[name*='first' i]",
                        "input[id*='name' i]",
                        "input[placeholder*='imię' i]",
                        "input[placeholder*='imie' i]",
                    ],
                },
                {
                    "name": "last_name",
                    "value": last_name,
                    "required": True,
                    "selectors": [
                        "input[placeholder='Last name']",
                        "input[name*='last' i]",
                        "input[name*='surname' i]",
                        "input[id*='last' i]",
                        "input[placeholder*='nazwisko' i]",
                    ],
                },
                {
                    "name": "email",
                    "value": email,
                    "required": True,
                    "selectors": [
                        "input[placeholder='E-mail']",
                        "input[type='email']",
                        "input[name*='email' i]",
                        "input[id*='email' i]",
                    ],
                },
            ]

            field_map = {item["name"]: item for item in field_definitions}
            filled_fields, intentionally_skipped = await self._fill_fields_human_like(
                page,
                logger,
                field_definitions,
                allow_partial_submit=True,
            )
            missing_after_fill = [name for name in field_map if name not in filled_fields and name not in intentionally_skipped]
            if missing_after_fill:
                logger.warning("FIELDS_NOT_FILLED", missing_fields=missing_after_fill)

            cv_id: str | None = None
            if user_data.get("cv_id"):
                cv_id = str(user_data.get("cv_id"))
            
            # Resume upload - GoWork specific
            if resume_path:
                resume_uploaded = False
                
                logger.info("ATTEMPTING_RESUME_UPLOAD", path=resume_path)
                
                # Check if file exists
                if os.path.exists(resume_path):
                    logger.info("RESUME_FILE_FOUND", path=resume_path, size=os.path.getsize(resume_path))
                    
                    # Method 1: Find file input by accept attribute
                    try:
                        file_input = page.locator("input[type='file'][accept*='.pdf']").first
                        if await file_input.count() > 0:
                            await file_input.set_input_files(resume_path)
                            resume_uploaded = True
                            logger.info("UPLOADED_RESUME_VIA_ACCEPT_SELECTOR")
                    except Exception as e:
                        logger.warning("ACCEPT_SELECTOR_FAILED", error=str(e))
                    
                    # Method 2: Find by the plus button and use file chooser
                    if not resume_uploaded:
                        try:
                            plus_label = page.locator("label.g-file-upload-input__label--plus-variant").first
                            if await plus_label.count() > 0:
                                logger.info("FOUND_PLUS_BUTTON")
                                async with page.expect_file_chooser() as fc_info:
                                    await plus_label.click()
                                file_chooser = await fc_info.value
                                await file_chooser.set_files(resume_path)
                                resume_uploaded = True
                                logger.info("UPLOADED_RESUME_VIA_PLUS_BUTTON")
                        except Exception as e:
                            logger.warning("PLUS_BUTTON_FAILED", error=str(e))
                    
                    # Method 3: Find any file input
                    if not resume_uploaded:
                        try:
                            file_input = page.locator("input[type='file']").first
                            if await file_input.count() > 0:
                                await file_input.set_input_files(resume_path)
                                resume_uploaded = True
                                logger.info("UPLOADED_RESUME_VIA_FILE_INPUT")
                        except Exception as e:
                            logger.warning("FILE_INPUT_FAILED", error=str(e))
                    
                    if resume_uploaded:
                        await self.random_delay(page)
                        logger.info("RESUME_UPLOAD_SUCCESS")

                        # Wait for backend processing and read cvId from page state.
                        await page.wait_for_timeout(2000)
                        try:
                            resolved_cv_id = await page.evaluate(
                                """
                                () => {
                                    const pickValue = (v) => (typeof v === 'string' && v.trim() ? v.trim() : null);

                                    // Common hidden input used by submit payload.
                                    const input = document.querySelector('input[name="cvId"], input[id="cvId"]');
                                    if (input && input.value) return pickValue(input.value);

                                    // DOM attributes on uploaded file widgets.
                                    const withData = document.querySelector('[data-cv-id]');
                                    if (withData) {
                                        const attr = withData.getAttribute('data-cv-id');
                                        if (attr) return pickValue(attr);
                                    }

                                    // Local storage candidates.
                                    const lsKeys = ['uploaded_cv', 'cv', 'cvId', 'candidate_cv'];
                                    for (const key of lsKeys) {
                                        const raw = localStorage.getItem(key);
                                        if (!raw) continue;
                                        if (raw.length < 120 && raw.includes('-')) {
                                            const direct = pickValue(raw);
                                            if (direct) return direct;
                                        }
                                        try {
                                            const parsed = JSON.parse(raw);
                                            if (parsed && typeof parsed === 'object') {
                                                if (parsed.id) return pickValue(parsed.id);
                                                if (parsed.cvId) return pickValue(parsed.cvId);
                                            }
                                        } catch {}
                                    }

                                    return null;
                                }
                                """
                            )
                            if isinstance(resolved_cv_id, str) and resolved_cv_id:
                                cv_id = resolved_cv_id
                                user_data["cv_id"] = resolved_cv_id
                                logger.info("CV_ID_FOUND", cv_id=resolved_cv_id)
                            else:
                                logger.warning("CV_ID_NOT_FOUND")
                        except Exception as cv_exc:
                            logger.warning("CV_ID_EXTRACT_FAILED", error=str(cv_exc))
                    else:
                        logger.warning("RESUME_UPLOAD_FAILED_ALL_METHODS")
                else:
                    logger.warning("RESUME_FILE_NOT_FOUND", path=resume_path)
            else:
                logger.warning("RESUME_PATH_NOT_PROVIDED")
            
            # Check and agree to terms (checkboxes) - ONLY VISIBLE ONES
            try:
                visible_checkboxes = await page.evaluate("""
                    () => {
                        const checkboxes = Array.from(document.querySelectorAll('input[type="checkbox"]'));
                        const visible = checkboxes.filter(cb => {
                            const rect = cb.getBoundingClientRect();
                            const style = window.getComputedStyle(cb);
                            return rect.width > 0 && rect.height > 0 && 
                                   style.visibility !== 'hidden' && 
                                   style.display !== 'none' &&
                                   cb.offsetParent !== null;
                        });
                        return visible.map(cb => ({
                            type: cb.type,
                            name: cb.name,
                            id: cb.id,
                            checked: cb.checked,
                            parentText: cb.closest('label') ? (cb.closest('label').innerText || '').trim() : '',
                            disabled: cb.disabled
                        }));
                    }
                """)
                logger.info("VISIBLE_CHECKBOXES_FOUND", count=len(visible_checkboxes), checkboxes=visible_checkboxes[:10])
                
                # Check only the visible checkboxes that are not already checked
                for idx, cb_info in enumerate(visible_checkboxes):
                    if not cb_info.get('checked') and not cb_info.get('disabled'):
                        try:
                            if cb_info.get('id'):
                                checkbox = page.locator(f"#{cb_info['id']}").first
                            elif cb_info.get('name'):
                                checkbox = page.locator(f"input[name='{cb_info['name']}']").first
                            else:
                                continue
                            
                            if await checkbox.count() > 0 and await checkbox.is_visible():
                                await self.random_delay(page)
                                await checkbox.check()
                                logger.info("CHECKED_CHECKBOX", text=cb_info.get('parentText', '')[:50])
                                await self.random_delay(page, 400, 1000)
                        except Exception as e:
                            logger.warning("CHECKBOX_CHECK_FAILED", error=str(e))
                
                # Specifically find and check the terms checkboxes by their text
                try:
                    terms_label = page.locator("label:has-text('Akceptuję Regulamin')").first
                    if await terms_label.count() > 0:
                        terms_checkbox = terms_label.locator("input[type='checkbox']").first
                        if await terms_checkbox.count() > 0:
                            is_checked = await terms_checkbox.is_checked()
                            if not is_checked:
                                await self.random_delay(page)
                                await terms_checkbox.check()
                                logger.info("CHECKED_TERMS_CHECKBOX_BY_TEXT")
                                await self.random_delay(page, 400, 1000)
                except Exception as e:
                    logger.warning("TERMS_CHECKBOX_NOT_FOUND", error=str(e))
                
                try:
                    consent_label = page.locator("label:has-text('Wyrażam zgodę na przetwarzanie')").first
                    if await consent_label.count() > 0:
                        consent_checkbox = consent_label.locator("input[type='checkbox']").first
                        if await consent_checkbox.count() > 0:
                            is_checked = await consent_checkbox.is_checked()
                            if not is_checked:
                                await self.random_delay(page)
                                await consent_checkbox.check()
                                logger.info("CHECKED_CONSENT_CHECKBOX_BY_TEXT")
                                await self.random_delay(page, 400, 1000)
                except Exception as e:
                    logger.warning("CONSENT_CHECKBOX_NOT_FOUND", error=str(e))
                
            except Exception as e:
                logger.warning("CHECKBOX_HANDLING_FAILED", error=str(e))

            # ========== ANTI-CAPTCHA SOLVING BEFORE SUBMIT ==========
            # Detect reCAPTCHA action from page scripts
            try:
                detected_action = await page.evaluate(
                    """
                    () => {
                        if (window.__grecaptcha_cfg && window.__grecaptcha_cfg.clients) {
                            const clients = Object.values(window.__grecaptcha_cfg.clients);
                            for (const client of clients) {
                                if (client && client.callback) {
                                    if (client.context && client.context.action) {
                                        return client.context.action;
                                    }
                                }
                            }
                        }
                        return 'form';
                    }
                    """
                )
                logger.info("DETECTED_RECAPTCHA_ACTION", action=detected_action)
            except Exception as action_detect_exc:
                logger.warning("ACTION_DETECTION_FAILED", error=str(action_detect_exc))
                detected_action = "form"

            # Try to solve reCAPTCHA with different score priorities
            for min_score in [0.9, 0.7, 0.5]:
                try:
                    logger.info("ANTICAPTCHA_CALLING_WITH_SCORE", min_score=min_score, action="form", detected_action=detected_action)
                    captcha_token = await self._solve_recaptcha_via_anticaptcha(
                        sitekey=sitekey,
                        pageurl=page.url,
                        logger=logger,
                        action="form",
                        min_score=min_score,
                    )
                    if captcha_token:
                        logger.info("CAPTCHA_SOLVED_WITH_SCORE", min_score=min_score, token_length=len(captcha_token))
                        break
                    else:
                        logger.warning("CAPTCHA_NOT_SOLVED_AT_SCORE", min_score=min_score)
                except Exception as score_exc:
                    logger.error("CAPTCHA_ATTEMPT_FAILED", min_score=min_score, error=str(score_exc))

            if not captcha_token:
                logger.warning("NO_CAPTCHA_TOKEN_RECEIVED", reason="All Anti-Captcha attempts failed")
            else:
                logger.info("CAPTCHA_TOKEN_READY_FOR_INJECTION", token_length=len(captcha_token))
           
                delay = random.randint(2000, 5000)
                logger.info("RECAPTCHA_PATCH_DELAY", delay_ms=delay)
                await page.wait_for_timeout(delay)

 
                await page.evaluate(f"""
                    (function() {{
                        if (window.__recaptcha_patched) return;
                        window.__recaptcha_patched = true;
                        window.__captcha_token = "{captcha_token}";
                        
                        if (typeof grecaptcha !== 'undefined') {{
                            grecaptcha.execute = function(sitekey, options) {{
                                console.log('Intercepted execute, returning token');
                                return Promise.resolve(window.__captcha_token);
                            }};
                        }}
                        
                        if (typeof grecaptcha !== 'undefined' && grecaptcha.enterprise) {{
                            grecaptcha.enterprise.execute = function(sitekey, options) {{
                                return Promise.resolve(window.__captcha_token);
                            }};
                        }}
                        
                        const textarea = document.getElementById('g-recaptcha-response');
                        if (textarea) {{
                            textarea.value = window.__captcha_token;
                            textarea.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        }}
                    }})();
                """)
                
                # Принудительный вызов execute
                await page.evaluate(f"""
                    (async function() {{
                        if (typeof grecaptcha !== 'undefined') {{
                            try {{
                                await grecaptcha.execute('{sitekey}', {{ action: 'form' }});
                                console.log('Manual execute completed');
                            }} catch(e) {{
                                console.log('Manual execute failed:', e);
                            }}
                        }}
                    }})();
                """)
                logger.info("RECAPTCHA_INTERCEPTED_AND_EXECUTED")
            # Set up route interceptor to inject token into AJAX request
            request_count = {"count": 0}
            
            async def modify_application_request(route):
                request = route.request
                if "/send-application" in request.url and request.method == "POST":
                    post_data = request.post_data
                    if post_data:
                        import json
                        try:
                            data = json.loads(post_data)
                            
                            # Inject pre-generated captcha token
                            if captcha_token:
                                data["gRecaptchaResponse"] = captcha_token
                                logger.info("CAPTCHA_TOKEN_INJECTED", token_length=len(captcha_token))
                            else:
                                logger.warning("CAPTCHA_TOKEN_NOT_AVAILABLE_FOR_INJECTION")
                            
                            # Add cvId if available
                            if user_data.get("cv_id") and not data.get("cvId"):
                                data["cvId"] = user_data["cv_id"]
                                logger.info("ADDED_CV_ID_TO_REQUEST", cv_id=user_data["cv_id"])
                            
                            # Update post_data with modified payload
                            new_post_data = json.dumps(data)
                            logger.info("REQUEST_PAYLOAD_MODIFIED", payload_keys=list(data.keys()))
                            await route.continue_(post_data=new_post_data)
                            return
                            
                        except Exception as e:
                            logger.error("REQUEST_MODIFICATION_FAILED", error=str(e))
                
                await route.continue_()
            
            submit_selectors = [
                "button[type='submit']",
                "button:has-text('Aplikuj')",
                "button:has-text('Wyślij')",
                "button.g-button.primary",
                "form button",
            ]
            semi_auto_mode = str(os.getenv("SEMI_AUTO_MODE", "false")).strip().lower() in {
                "1",
                "true",
                "yes",
                "on",
            }
            logger.info("SEMI_AUTO_MODE_STATUS", enabled=semi_auto_mode)

            if semi_auto_mode:
                logger.info("SEMI_AUTO_MODE_ENABLED", step="awaiting_manual_submit")
                logger.info("SEMI_AUTO_MODE: Please manually click 'Aplikuj' button")
                before_submit_url = page.url
                try:
                    input("SEMI_AUTO_MODE: Please manually click 'Aplikuj' button, then press Enter to continue...")
                    logger.info("SEMI_AUTO_MODE_CONTINUE_RECEIVED")
                except Exception as semi_auto_exc:
                    logger.warning("SEMI_AUTO_MODE_INPUT_FAILED", error=str(semi_auto_exc))
                submit_clicked = True
            else:
                logger.info("SEMI_AUTO_MODE_DISABLED", step="auto_submit")
                submit_clicked, before_submit_url = await self._submit_with_possible_retry(
                    page,
                    logger,
                    submit_selectors,
                    field_map,
                    intentionally_skipped,
                )

            if not submit_clicked or not before_submit_url:
                return {"status": "failed", "error": "submit_not_clicked", "captcha_encountered": False}
            
            # Wait longer because GoWork sometimes processes submit asynchronously.
            await page.wait_for_timeout(15000)
            current_url = page.url
            before_parts = urlparse(before_submit_url)
            current_parts = urlparse(current_url)

            # Redirect or query/fragment change after submit can indicate completion.
            if current_url != before_submit_url:
                logger.info("SUCCESS_CONFIRMED_BY_URL_CHANGE", before=before_submit_url, after=current_url)
                return {"status": "sent", "error": None, "captcha_encountered": False}
            if (
                current_parts.query != before_parts.query
                or current_parts.fragment != before_parts.fragment
            ):
                logger.info(
                    "SUCCESS_CONFIRMED_BY_URL_PARAMS_CHANGE",
                    before=before_submit_url,
                    after=current_url,
                    before_query=before_parts.query,
                    after_query=current_parts.query,
                )
                return {"status": "sent", "error": None, "captcha_encountered": False}

            # Check success in several known variants.
            thank_you_selectors = [
                "div.g-apply-modal-thank-you-page",
                "div.g-thank-you-page",
                "h3:has-text('Dziękujemy')",
                "div.g-apply-modal-thank-you-page h3:has-text('Dziękujemy')",
                "div.g-apply-modal-thank-you-page h4:has-text('Twoja aplikacja została przesłana')",
                "text=Twoja aplikacja została przesłana",
            ]

            for selector in thank_you_selectors:
                try:
                    locator = page.locator(selector).first
                    if await locator.count() > 0 and await locator.is_visible():
                        logger.info("SUCCESS_CONFIRMED_BY_MODAL", selector=selector)
                        return {"status": "sent", "error": None, "captcha_encountered": False}
                except Exception:
                    continue

            # Fallback to page text because GoWork may render success without expected container.
            body_text = ""
            html_content = ""
            try:
                body_text = await page.evaluate("() => (document.body && document.body.innerText) ? document.body.innerText : ''")
            except Exception:
                body_text = ""
            try:
                html_content = await page.content()
            except Exception:
                html_content = ""

            body_text_lower = body_text.lower()
            success_markers = [
                "dziękujemy",
                "dziekujemy",
                "twoja aplikacja została przesłana",
                "twoja aplikacja zostala przeslana",
                "aplikacja została przesłana",
                "aplikacja zostala przeslana",
                "potwierdzenie",
                "success",
                "sprawdź email",
                "sprawdz email",
                "sprawdź e-mail",
                "sprawdz e-mail",
            ]
            if any(marker in body_text_lower for marker in success_markers):
                logger.info("SUCCESS_CONFIRMED_BY_TEXT_FALLBACK")
                return {"status": "sent", "error": None, "captcha_encountered": False}

            error_markers = [
                "błąd",
                "blad",
                "nie udało",
                "nie udalo",
                "spróbuj ponownie",
                "sprobuj ponownie",
                "invalid",
                "error",
            ]
            has_error_marker = any(marker in body_text_lower for marker in error_markers)

            screenshot_path = "gowork_success_modal_missing.png"
            try:
                await page.screenshot(path=screenshot_path, full_page=True)
            except Exception:
                screenshot_path = "screenshot_failed"

            visible_text_preview = body_text.replace("\n", " ").strip()[:1000]
            html_preview = " ".join(html_content.split())[:1000]

            logger.warning(
                "SUCCESS_MODAL_NOT_FOUND",
                expected_selector="div.g-apply-modal-thank-you-page",
                current_url=current_url,
                visible_text_preview=visible_text_preview,
                html_preview=html_preview,
                screenshot_path=screenshot_path,
            )

            if has_error_marker:
                return {"status": "failed", "error": "submission_rejected", "captcha_encountered": False}

            logger.warning("SUBMITTED_NOT_CONFIRMED", current_url=current_url)
            return {
                "status": "sent",
                "error": None,
                "captcha_encountered": False,
                "confirmation": "unconfirmed",
            }
            
        except Exception as exc:
            logger.error("APPLY_FAILED", error=exc_text(exc), url=url)
            return {"status": "failed", "error": f"apply_failed: {exc_text(exc)[:80]}", "captcha_encountered": False}

    async def _close_notification_modal(self, page: Any, logger: Any) -> None:
        close_selectors = [
            "button[aria-label='Zamknij']",
            "button[aria-label='Close']",
            "[data-testid='modal-close']",
            ".modal__close",
            ".modal .close",
            "button:has-text('×')",
            "button:has-text('Zamknij')",
            "div[role='dialog'] button[aria-label*='zamknij' i]",
        ]
        for selector in close_selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.click(timeout=1500)
                    await page.wait_for_timeout(250)
                    logger.info("gowork_notification_modal_closed", selector=selector)
                    return
            except Exception:
                continue

    async def _has_login_gate(self, page: Any) -> bool:
        login_selectors = [
            "input[type='password']",
            "input[name*='password' i]",
            "input[name*='haslo' i]",
            "button:has-text('Zaloguj')",
            "button:has-text('Log in')",
            "button:has-text('Sign in')",
            "form[action*='login' i]",
            "[data-testid*='login' i]",
        ]
        for selector in login_selectors:
            try:
                if await page.locator(selector).count() > 0:
                    return True
            except Exception:
                continue
        return False

    async def _has_external_apply_link(self, page: Any) -> bool:
        selectors = [
            ".g-apply-buttons-box a[href*='pracodaw']",
            ".g-apply-buttons-box a[href*='employer' i]",
            ".g-apply-buttons-box a[href^='http']:not([href*='gowork.pl'])",
            "a:has-text('Przejdź na stronę pracodawcy')",
            "a:has-text('Przejdz na strone pracodawcy')",
            "a:has-text('Aplikuj na stronie pracodawcy')",
            "a:has-text('Apply on employer site')",
        ]
        for scope in self._iter_scopes(page):
            for selector in selectors:
                try:
                    if await scope.locator(selector).first.count() > 0:
                        return True
                except Exception:
                    continue
        return False

    async def _visible_button_preview(self, page: Any) -> list[str]:
        try:
            previews: list[str] = []
            for scope in self._iter_scopes(page):
                try:
                    labels = await scope.evaluate(
                        """
                        () => {
                            const nodes = Array.from(document.querySelectorAll('button, a.g-button, a[role="button"]'));
                            const visible = nodes.filter((el) => {
                                const style = window.getComputedStyle(el);
                                const rect = el.getBoundingClientRect();
                                return style && style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
                            });
                            return visible
                                .map((el) => (el.innerText || el.textContent || '').trim())
                                .filter((text) => text.length > 0)
                                .slice(0, 8);
                        }
                        """
                    )
                    if labels:
                        previews.extend(labels)
                except Exception:
                    continue
            dedup: list[str] = []
            for label in previews:
                if label not in dedup:
                    dedup.append(label)
            return dedup[:12]
        except Exception:
            return []

    async def _page_diagnostics(self, page: Any) -> dict[str, Any]:
        title = ""
        current_url = ""
        html_sample = ""
        frame_count = 0

        try:
            title = await page.title()
        except Exception:
            title = ""

        try:
            current_url = page.url
        except Exception:
            current_url = ""

        try:
            frame_count = len(page.frames)
        except Exception:
            frame_count = 0

        try:
            content = await page.content()
            html_sample = " ".join(content.split())[:240]
        except Exception:
            html_sample = ""

        return {
            "page_url": current_url,
            "page_title": title,
            "frame_count": frame_count,
            "html_sample": html_sample,
        }

    async def _is_antibot_challenge(self, page: Any) -> bool:
        title = ""
        body = ""

        try:
            title = (await page.title() or "").lower()
        except Exception:
            title = ""

        if "just a moment" in title or "attention required" in title:
            return True

        try:
            body = (await page.content() or "").lower()
        except Exception:
            body = ""

        challenge_tokens = [
            "cf-challenge",
            "cloudflare",
            "challenge-platform",
            "turnstile",
            "just a moment...",
            "verify you are human",
        ]
        return any(token in body for token in challenge_tokens)

    @staticmethod
    def _split_name(full_name: str) -> tuple[str, str]:
        cleaned = " ".join(full_name.split())
        if not cleaned:
            return "", ""
        parts = cleaned.split(" ", 1)
        if len(parts) == 1:
            return parts[0], ""
        return parts[0], parts[1]

    @staticmethod
    def _resolve_resume_path(user_data: dict[str, Any]) -> str | None:
        candidates = [
            user_data.get("resume_path"),
            user_data.get("cv_path"),
            user_data.get("resume_file_path"),
            user_data.get("cv_file_path"),
        ]
        for candidate in candidates:
            if not candidate:
                continue
            p = Path(str(candidate))
            if p.exists() and p.is_file():
                return str(p)
        
        # Also try to find in current directory
        import os
        for ext in ['.pdf', '.txt', '.doc', '.docx']:
            test_path = f"test_cv{ext}"
            if os.path.exists(test_path):
                return os.path.abspath(test_path)
        
        return None

    async def _click_first_match(self, page: Any, selectors: list[str], timeout: int) -> None:
        per_selector_timeout = max(800, min(timeout, 2500))
        for scope in self._iter_scopes(page):
            for selector in selectors:
                try:
                    locator = scope.locator(selector).first
                    await locator.wait_for(state="visible", timeout=per_selector_timeout)
                    if await locator.count() > 0:
                        await locator.scroll_into_view_if_needed()
                        await locator.click(timeout=per_selector_timeout)
                        await page.wait_for_timeout(400)
                        return
                except Exception:
                    continue
        raise RuntimeError(f"click_target_not_found: {' | '.join(selectors)}")

    async def _try_click_first_match(self, page: Any, selectors: list[str], timeout: int) -> bool:
        per_selector_timeout = max(800, min(timeout, 2500))
        for scope in self._iter_scopes(page):
            for selector in selectors:
                try:
                    locator = scope.locator(selector).first
                    await locator.wait_for(state="visible", timeout=per_selector_timeout)
                    if await locator.count() > 0:
                        await locator.scroll_into_view_if_needed()
                        await locator.click(timeout=per_selector_timeout)
                        await page.wait_for_timeout(350)
                        return True
                except Exception:
                    continue
        return False

    @staticmethod
    def _iter_scopes(page: Any) -> list[Any]:
        scopes: list[Any] = [page]
        try:
            for frame in page.frames:
                scopes.append(frame)
        except Exception:
            pass
        return scopes

    async def _fill_first_match(self, page: Any, selectors: list[str], value: str) -> None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.fill(value)
                    return
            except Exception:
                continue
        raise RuntimeError(f"input_not_found: {' | '.join(selectors)}")

    async def _set_file_first_match(self, page: Any, selectors: list[str], file_path: str) -> None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.set_input_files(file_path)
                    return
            except Exception:
                continue
        raise RuntimeError(f"file_input_not_found: {' | '.join(selectors)}")
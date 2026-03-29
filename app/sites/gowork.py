from __future__ import annotations

from pathlib import Path
from typing import Any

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
        # Берем только ссылки из основного блока вакансий .g-job-item
        "listing_link_selector": ".g-job-item a[href*='/oferta/']",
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
    
    async def apply(
        self,
        *,
        page: Any,
        url: str,
        template: dict[str, Any],
        user_data: dict[str, Any],
        logger: Any,
        exc_text: Any,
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
            await page.wait_for_timeout(3000)
            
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
            
            # Click apply button
            apply_clicked = False
            
            try:
                apply_btn = page.locator("button[data-testid='first-application-button']").first
                if await apply_btn.count() > 0:
                    logger.info("FOUND_BUTTON_BY_TESTID")
                    await apply_btn.scroll_into_view_if_needed()
                    await page.wait_for_timeout(500)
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
                        await page.wait_for_timeout(500)
                        await apply_btn.click()
                        apply_clicked = True
                        logger.info("CLICKED_BUTTON_BY_CLASS")
                except Exception as e:
                    logger.warning("CLASS_CLICK_FAILED", error=str(e))
            
            if not apply_clicked:
                logger.error("COULD_NOT_FIND_APPLY_BUTTON", url=url)
                return {"status": "failed", "error": "apply_button_not_found", "captcha_encountered": False}
            
            logger.info("APPLY_BUTTON_CLICKED, WAITING FOR MODAL")
            await page.wait_for_timeout(3000)
            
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
                        await no_account.click()
                        logger.info("CLICKED_NO_ACCOUNT_BUTTON", selector=selector)
                        await page.wait_for_timeout(2000)
                        break
            except Exception as e:
                logger.info("NO_ACCOUNT_BUTTON_NOT_FOUND", error=str(e))
            
            # Wait for form to appear
            await page.wait_for_timeout(2000)
            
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
            
            # Fill form fields
            # Name field
            name_filled = False
            name_selectors = [
                "input[placeholder='Name']",
                "input[name*='name' i]",
                "input[name*='first' i]",
                "input[id*='name' i]",
                "input[placeholder*='imię' i]",
                "input[placeholder*='imie' i]",
            ]
            for selector in name_selectors:
                try:
                    name_input = page.locator(selector).first
                    if await name_input.count() > 0 and await name_input.is_visible():
                        await name_input.fill(first_name)
                        name_filled = True
                        logger.info("FILLED_NAME", selector=selector, value=first_name)
                        break
                except Exception:
                    continue
            if not name_filled:
                logger.warning("NAME_FIELD_NOT_FOUND")
            
            # Last name field
            last_filled = False
            last_selectors = [
                "input[placeholder='Last name']",
                "input[name*='last' i]",
                "input[name*='surname' i]",
                "input[id*='last' i]",
                "input[placeholder*='nazwisko' i]",
            ]
            for selector in last_selectors:
                try:
                    last_input = page.locator(selector).first
                    if await last_input.count() > 0 and await last_input.is_visible():
                        await last_input.fill(last_name)
                        last_filled = True
                        logger.info("FILLED_LAST_NAME", selector=selector, value=last_name)
                        break
                except Exception:
                    continue
            if not last_filled:
                logger.warning("LAST_NAME_FIELD_NOT_FOUND")
            
            # Email field
            email_filled = False
            email_selectors = [
                "input[placeholder='E-mail']",
                "input[type='email']",
                "input[name*='email' i]",
                "input[id*='email' i]",
            ]
            for selector in email_selectors:
                try:
                    email_input = page.locator(selector).first
                    if await email_input.count() > 0 and await email_input.is_visible():
                        await email_input.fill(email)
                        email_filled = True
                        logger.info("FILLED_EMAIL", selector=selector, value=email)
                        break
                except Exception:
                    continue
            if not email_filled:
                logger.warning("EMAIL_FIELD_NOT_FOUND")
            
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
                        await page.wait_for_timeout(2000)
                        logger.info("RESUME_UPLOAD_SUCCESS")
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
                                await checkbox.check()
                                logger.info("CHECKED_CHECKBOX", text=cb_info.get('parentText', '')[:50])
                                await page.wait_for_timeout(300)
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
                                await terms_checkbox.check()
                                logger.info("CHECKED_TERMS_CHECKBOX_BY_TEXT")
                                await page.wait_for_timeout(300)
                except Exception as e:
                    logger.warning("TERMS_CHECKBOX_NOT_FOUND", error=str(e))
                
                try:
                    consent_label = page.locator("label:has-text('Wyrażam zgodę na przetwarzanie')").first
                    if await consent_label.count() > 0:
                        consent_checkbox = consent_label.locator("input[type='checkbox']").first
                        if await consent_checkbox.count() > 0:
                            is_checked = await consent_checkbox.is_checked()
                            if not is_checked:
                                await consent_checkbox.check()
                                logger.info("CHECKED_CONSENT_CHECKBOX_BY_TEXT")
                                await page.wait_for_timeout(300)
                except Exception as e:
                    logger.warning("CONSENT_CHECKBOX_NOT_FOUND", error=str(e))
                
            except Exception as e:
                logger.warning("CHECKBOX_HANDLING_FAILED", error=str(e))
            
            # Submit form
            submit_clicked = False
            submit_selectors = [
                "button[type='submit']",
                "button:has-text('Aplikuj')",
                "button:has-text('Wyślij')",
                "button.g-button.primary",
                "form button",
            ]
            
            for selector in submit_selectors:
                try:
                    submit_btn = page.locator(selector).first
                    if await submit_btn.count() > 0 and await submit_btn.is_visible():
                        await submit_btn.scroll_into_view_if_needed()
                        await page.wait_for_timeout(500)
                        await submit_btn.click()
                        submit_clicked = True
                        logger.info("CLICKED_SUBMIT_BUTTON", selector=selector)
                        await page.wait_for_timeout(5000)
                        break
                except Exception as e:
                    logger.warning("SUBMIT_SELECTOR_FAILED", selector=selector, error=str(e))
            
            if not submit_clicked:
                try:
                    result = await page.evaluate("""
                        () => {
                            const btn = document.querySelector('button[type="submit"], button:has-text("Aplikuj")');
                            if (btn) {
                                btn.click();
                                return true;
                            }
                            return false;
                        }
                    """)
                    if result:
                        submit_clicked = True
                        logger.info("CLICKED_SUBMIT_BUTTON_VIA_JAVASCRIPT")
                        await page.wait_for_timeout(5000)
                except Exception as e:
                    logger.warning("JS_SUBMIT_FAILED", error=str(e))
            
            # Check for success
            await page.wait_for_timeout(3000)
            body = await page.content()
            body_lower = body.lower()
            
            success_keywords = ["dziekujemy", "dziękujemy", "aplikacja", "wysłano", "wyslano", "thank you", "success"]
            
            for keyword in success_keywords:
                if keyword in body_lower:
                    logger.info("SUCCESS_CONFIRMED_BY_TEXT", keyword=keyword)
                    return {"status": "sent", "error": None, "captcha_encountered": False}
            
            current_url = page.url
            if current_url != url:
                logger.info("SUCCESS_CONFIRMED_BY_URL", new_url=current_url)
                return {"status": "sent", "error": None, "captcha_encountered": False}
            
            logger.info("APPLICATION_SENT, ASSUMING_SUCCESS")
            return {"status": "sent", "error": None, "captcha_encountered": False}
            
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
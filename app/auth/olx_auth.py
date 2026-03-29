from __future__ import annotations

from typing import Any

try:
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError
    from playwright.async_api import async_playwright
except Exception:  # pragma: no cover
    PlaywrightTimeoutError = Exception
    async_playwright = None

from app.services.logger import LoggerService


class OLXAuthError(Exception):
    pass


class OLXAuthenticator:
    def __init__(self) -> None:
        self.logger = LoggerService("auto_apply.olx_auth")

    async def login(self, email: str, password: str) -> list[dict[str, Any]]:
        if not async_playwright:
            raise OLXAuthError("playwright_not_available")
        if not email or not password:
            raise OLXAuthError("missing_credentials")

        login_url = "https://www.olx.pl/konto/?ref%5B0%5D=header_myaccount"
        self.logger.info("olx_login_started", email=email)

        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                context = await browser.new_context()
                page = await context.new_page()

                await page.goto(login_url, wait_until="domcontentloaded", timeout=60000)
                await self._dismiss_cookie_banner(page)
                await self._ensure_login_form(page)

                await self._fill_first_match(
                    page,
                    [
                        "form[data-testid='login-form'] input#username",
                        "input[name='username']",
                        "input[name='email']",
                        "input[type='email']",
                        "#username",
                    ],
                    email,
                )
                await self._fill_first_match(
                    page,
                    [
                        "form[data-testid='login-form'] input#password",
                        "input[name='password']",
                        "input[type='password']",
                        "#password",
                    ],
                    password,
                )

                try:
                    await self._click_first_match(
                        page,
                        [
                            "button[data-testid='login-submit-button']",
                            "button#Login[type='submit']",
                            "form[data-testid='login-form'] button[type='submit']",
                            "button[type='submit']",
                            "button:has-text('Zaloguj')",
                            "button:has-text('Log in')",
                            "button:has-text('Continue')",
                        ],
                    )
                except OLXAuthError:
                    submitted = await self._submit_login_fallback(page)
                    if not submitted:
                        raise

                try:
                    await page.wait_for_load_state("networkidle", timeout=15000)
                except PlaywrightTimeoutError:
                    pass
                await page.wait_for_timeout(1500)

                cookies = await context.cookies()
                current_url = page.url.lower()
                still_on_login_form = await page.locator("form[data-testid='login-form']").count() > 0

                def _looks_like_auth_cookie(name: str) -> bool:
                    tokenized = name.lower()
                    markers = ["token", "session", "sid", "auth", "jwt", "oauth"]
                    return any(marker in tokenized for marker in markers)

                has_auth_like_cookie = any(
                    isinstance(cookie, dict)
                    and "olx" in str(cookie.get("domain", "")).lower()
                    and bool(cookie.get("value"))
                    and _looks_like_auth_cookie(str(cookie.get("name", "")))
                    for cookie in cookies
                )

                if has_auth_like_cookie and "login.olx.pl" not in current_url:
                    await browser.close()
                    self.logger.info("olx_login_success", email=email, cookies_count=len(cookies))
                    return cookies

                if still_on_login_form or "logowanie" in current_url:
                    page_text = ""
                    try:
                        page_text = (await page.locator("body").inner_text()).lower()
                    except Exception:
                        page_text = ""
                    invalid_markers = [
                        "nieprawid",
                        "niepopraw",
                        "invalid",
                        "wrong password",
                        "zly email",
                        "zly e-mail",
                        "zle haslo",
                        "złe hasło",
                        "błęd",
                        "blad",
                    ]
                    if page_text and any(marker in page_text for marker in invalid_markers):
                        await browser.close()
                        raise OLXAuthError("invalid_credentials")

                    challenge_markers = [
                        "captcha",
                        "nie jestem robotem",
                        "spróbuj ponownie",
                        "sprobuj ponownie",
                        "zbyt wiele prób",
                        "zbyt wiele prob",
                        "potwierd",
                        "weryfik",
                    ]
                    if page_text and any(marker in page_text for marker in challenge_markers):
                        self.logger.warning(
                            "olx_login_challenge_detected",
                            email=email,
                            current_url=current_url,
                            cookies_count=len(cookies),
                        )
                        await browser.close()
                        raise OLXAuthError("login_challenge_required")

                    self.logger.warning(
                        "olx_login_incomplete",
                        email=email,
                        current_url=current_url,
                        still_on_login_form=still_on_login_form,
                        cookies_count=len(cookies),
                        has_auth_like_cookie=has_auth_like_cookie,
                    )
                    await browser.close()
                    raise OLXAuthError("login_not_completed")

                await browser.close()

                if not cookies:
                    raise OLXAuthError("empty_cookies_after_login")

                self.logger.info("olx_login_success", email=email, cookies_count=len(cookies))
                return cookies
        except OLXAuthError:
            raise
        except Exception as exc:
            self.logger.error("olx_login_failed", email=email, error=str(exc))
            raise OLXAuthError(f"login_failed: {exc}") from exc

    async def _ensure_login_form(self, page: Any) -> None:
        try:
            await page.wait_for_selector("form[data-testid='login-form']", timeout=6000)
            return
        except Exception:
            pass

        # On some OLX states the register tab is active first; switch explicitly.
        tab_selectors = [
            "div[data-testid='tabs'] button:has-text('Zaloguj się')",
            "header button:has-text('Zaloguj się')",
            "button:has-text('Zaloguj się')",
        ]
        for selector in tab_selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.click(timeout=4000)
                    await page.wait_for_timeout(300)
                    break
            except Exception:
                continue

        await page.wait_for_selector("form[data-testid='login-form']", timeout=8000)

    async def _dismiss_cookie_banner(self, page: Any) -> None:
        selectors = [
            "#onetrust-accept-btn-handler",
            "button:has-text('Akceptuj')",
            "button:has-text('Akceptuję')",
            "button:has-text('Accept all')",
            "button:has-text('Accept')",
        ]
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.click(timeout=3000)
                    await page.wait_for_timeout(400)
                    return
            except Exception:
                continue

    async def _fill_first_match(self, page: Any, selectors: list[str], value: str) -> None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.fill(value)
                    return
            except Exception:
                continue
        raise OLXAuthError(f"input_not_found: {' | '.join(selectors)}")

    async def _click_first_match(self, page: Any, selectors: list[str]) -> None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() > 0:
                    await locator.click(timeout=10000)
                    return
            except Exception:
                continue
        raise OLXAuthError(f"submit_button_not_found: {' | '.join(selectors)}")

    async def _submit_login_fallback(self, page: Any) -> bool:
        # Some OLX variants can hide/replace the button; submit the form directly as fallback.
        try:
            password_input = page.locator("form[data-testid='login-form'] input#password").first
            if await password_input.count() > 0:
                await password_input.press("Enter")
                await page.wait_for_timeout(500)
                return True
        except Exception:
            pass

        try:
            return await page.evaluate(
                """
                () => {
                    const form = document.querySelector("form[data-testid='login-form']");
                    if (!form) return false;
                    if (typeof form.requestSubmit === 'function') {
                        form.requestSubmit();
                        return true;
                    }
                    form.submit();
                    return true;
                }
                """
            )
        except Exception:
            return False

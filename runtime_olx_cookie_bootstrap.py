from __future__ import annotations

import asyncio
import os
from urllib.parse import urlparse

from app.auth.cookie_manager import CookieManager

try:
    from playwright.async_api import async_playwright
except Exception:  # pragma: no cover
    async_playwright = None


def _normalize_domain(domain: str) -> str:
    value = domain.strip().lower()
    if "olx" in value:
        return "olx"
    return value or "site"


async def main() -> int:
    if not async_playwright:
        print("Playwright is not available")
        return 2

    email = os.getenv("OLX_TEST_EMAIL", "").strip()
    user_id = os.getenv("OLX_USER_ID", "").strip() or email
    target_domain = _normalize_domain(os.getenv("OLX_COOKIE_DOMAIN", "olx"))
    start_url = os.getenv("OLX_LOGIN_URL", "https://www.olx.pl/konto/?ref%5B0%5D=header_myaccount").strip()

    if not user_id:
        print("Set OLX_TEST_EMAIL or OLX_USER_ID before running bootstrap")
        return 2

    print("Opening visible browser for manual OLX login...")
    print(f"Start URL: {start_url}")
    print("1) Complete login manually in browser")
    print("2) Wait until account appears logged in")
    print("3) Return here and press Enter")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(start_url, wait_until="domcontentloaded", timeout=60000)

        # Block until user confirms manual login finished.
        await asyncio.to_thread(input, "Press Enter after successful login...")

        cookies = await context.cookies()
        await browser.close()

    if not cookies:
        print("No cookies captured")
        return 1

    origin_domain = urlparse(start_url).netloc
    cookie_manager = CookieManager()
    cookie_manager.save_cookies(str(user_id), target_domain or origin_domain, cookies)

    print(f"Saved {len(cookies)} cookies for user_id={user_id} domain={target_domain}")
    print("Bootstrap completed. Re-run POST /api/auto-apply with the same user id/email.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

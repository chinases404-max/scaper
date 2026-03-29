from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from app.services.auth_service import AuthService


async def main() -> int:
    email = os.getenv("OLX_TEST_EMAIL", "").strip()
    password = os.getenv("OLX_TEST_PASSWORD", "").strip()

    if not email or not password or "{" in email or "{" in password:
        print("Missing real credentials. Set OLX_TEST_EMAIL and OLX_TEST_PASSWORD.")
        return 2

    user_data = {
        "id": email,
        "email": email,
        "password": password,
    }

    auth = AuthService()

    print("=== First call: login/save cookies ===")
    cookies_first = await auth.get_cookies(email, user_data, domain="olx")
    print(f"first_count={len(cookies_first)}")

    cookie_file = Path("cookies") / f"user_{email.replace('@', '_').replace('.', '_')}_olx_cookies.json"
    print(f"cookie_file_exists={cookie_file.exists()}")
    if cookie_file.exists():
        try:
            raw = json.loads(cookie_file.read_text(encoding="utf-8"))
            print(f"cookie_file_count={len(raw.get('cookies', []))}")
        except Exception as exc:
            print(f"cookie_file_read_error={exc}")

    print("=== Second call: reuse cookies ===")
    cookies_second = await auth.get_cookies(email, user_data, domain="olx")
    print(f"second_count={len(cookies_second)}")

    if cookies_first and cookies_second:
        print("RESULT=OK")
        return 0

    print("RESULT=FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

from __future__ import annotations

import asyncio
import os
import re
from typing import Any

import httpx

from app.config import settings
from app.services.logger import LoggerService


class CaptchaService:
    def __init__(self) -> None:
        self.nopecha_key = os.getenv("NOPECHA_API_KEY", settings.nopecha_api_key or "")
        self.azcaptcha_key = os.getenv("AZCAPTCHA_API_KEY", settings.azcaptcha_api_key or "")
        self.twocaptcha_key = os.getenv("TWOCAPTCHA_API_KEY", "")
        self.timeout = int(os.getenv("CAPTCHA_TIMEOUT_SEC", str(settings.captcha_timeout_sec)))
        self.logger = LoggerService("auto_apply.captcha")

    def _extract_site_key(self, html: str) -> str | None:
        """Extract reCAPTCHA site key from HTML"""
        patterns = [
            r'data-sitekey=["\']([^"\']+)["\']',
            r'sitekey["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'g-recaptcha[^>]*data-sitekey=["\']([^"\']+)["\']',
            r'recaptcha[^>]*sitekey=["\']([^"\']+)["\']',
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                return match.group(1)
        return None

    def _is_content_blocked_by_antibot(self, html: str) -> bool:
        """Check if content is actually blocked by anti-bot"""
        job_content_indicators = [
            "g-job-item",
            "oferta/",
            "praca/",
            "job-offer",
        ]
        
        html_lower = html.lower()
        for indicator in job_content_indicators:
            if indicator in html_lower:
                return False  # Content present, not blocked
                
        return True  # No job content, likely blocked

    async def solve_if_needed(self, html: str, site_url: str) -> tuple[bool, str | None, str | None]:
        """Check if captcha is present and solve it"""
        
        # Special handling for GoWork Origin-Trial
        if "gowork.pl" in site_url:
            # Origin-Trial is not a captcha we can solve automatically
            if "origin-trial" in html.lower():
                # Check if it's actually blocking content
                if self._is_content_blocked_by_antibot(html):
                    self.logger.warning(
                        "gowork_origin_trial_blocking",
                        url=site_url,
                        message="Anti-bot protection active"
                    )
                    return False, "origin_trial_antibot_blocking", None
                else:
                    # Origin-Trial present but content is visible - ignore
                    self.logger.info("origin_trial_present_but_content_visible", url=site_url)
                    return True, None, None
        
        # Check for actual captcha
        has_captcha = bool(re.search(r'g-recaptcha|recaptcha|cf-challenge|captcha', html, re.IGNORECASE))
        
        if not has_captcha:
            return True, None, None
        
        # Try to extract site key
        site_key = self._extract_site_key(html)
        if not site_key:
            self.logger.warning("captcha_detected_without_sitekey", url=site_url)
            # Don't fail - maybe it's a false positive
            return True, None, None
        
        # Check if we have API keys to solve captcha
        if not self.nopecha_key and not self.azcaptcha_key:
            self.logger.warning("no_captcha_api_keys", url=site_url)
            # Return success without solving - let the site handle it
            return True, None, None
        
        # Try to solve
        token = await self.solve_recaptcha(site_key=site_key, page_url=site_url)
        if token:
            return True, None, token
        
        # If solving failed, don't block the application
        self.logger.warning("captcha_solving_failed_proceeding_anyway", url=site_url)
        return True, None, None

    async def solve_recaptcha(self, site_key: str, page_url: str) -> str | None:
        token = await self._try_nopecha(site_key, page_url)
        if token:
            return token
        token = await self._try_azcaptcha(site_key, page_url)
        if token:
            return token
        return await self._try_twocaptcha(site_key, page_url)

    async def solve_recaptcha_v3(self, site_key: str, page_url: str, action: str = "submit") -> str | None:
        """Solve reCAPTCHA v3 (invisible) token"""
        self.logger.info("solving_recaptcha_v3", sitekey=site_key, action=action)
        return await self._try_twocaptcha_v3(site_key, page_url, action)

    async def _try_nopecha(self, site_key: str, page_url: str) -> str | None:
        if not self.nopecha_key:
            return None
        
        # Nopecha API endpoint might be different
        endpoints = [
            "https://api.nopecha.com/solve",
            "https://nopecha.com/api/v1/solve",
        ]
        
        for endpoint in endpoints:
            try:
                payload = {
                    "key": self.nopecha_key, 
                    "type": "recaptcha", 
                    "sitekey": site_key, 
                    "url": page_url
                }
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(endpoint, json=payload)
                    if response.status_code == 200:
                        data = response.json()
                        if isinstance(data.get("data"), str) and data["data"]:
                            return data["data"]
                        if isinstance(data.get("data"), list) and data["data"]:
                            return data["data"][0]
            except Exception as exc:
                self.logger.warning(f"nopecha_endpoint_failed", endpoint=endpoint, error=str(exc))
                continue
        return None

    async def _try_azcaptcha(self, site_key: str, page_url: str) -> str | None:
        if not self.azcaptcha_key:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                task_resp = await client.post(
                    "https://api.azcaptcha.com/createTask",
                    json={
                        "clientKey": self.azcaptcha_key,
                        "task": {
                            "type": "NoCaptchaTaskProxyless",
                            "websiteURL": page_url,
                            "websiteKey": site_key,
                        },
                    },
                )
                task_resp.raise_for_status()
                task_id = task_resp.json().get("taskId")
                if not task_id:
                    return None
                for _ in range(30):
                    await asyncio.sleep(3)
                    res = await client.post(
                        "https://api.azcaptcha.com/getTaskResult",
                        json={"clientKey": self.azcaptcha_key, "taskId": task_id},
                    )
                    res.raise_for_status()
                    data = res.json()
                    if data.get("status") == "ready":
                        return data.get("solution", {}).get("gRecaptchaResponse")
                return None
        except Exception as exc:
            self.logger.warning("azcaptcha_failed", error=str(exc))
            return None

    async def _try_twocaptcha(self, site_key: str, page_url: str) -> str | None:
        """Solve reCAPTCHA v2 using 2Captcha"""
        if not self.twocaptcha_key:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                # Submit captcha
                submit_resp = await client.post(
                    "http://2captcha.com/api/upload",
                    data={
                        "key": self.twocaptcha_key,
                        "method": "userrecaptcha",
                        "googlekey": site_key,
                        "pageurl": page_url,
                    },
                )
                submit_resp.raise_for_status()
                response_text = submit_resp.text
                
                if "ERROR" in response_text:
                    self.logger.warning("twocaptcha_submit_error", response=response_text)
                    return None
                
                # Extract captcha ID
                captcha_id = response_text.split("|")[1] if "|" in response_text else None
                if not captcha_id:
                    self.logger.warning("twocaptcha_no_captcha_id", response=response_text)
                    return None
                
                # Poll for result
                for attempt in range(60):  # Poll for up to 5 minutes
                    await asyncio.sleep(5)
                    
                    result_resp = await client.get(
                        "http://2captcha.com/api/res",
                        params={
                            "key": self.twocaptcha_key,
                            "action": "get",
                            "captchaid": captcha_id,
                            "json": 1,
                        },
                    )
                    result_resp.raise_for_status()
                    result_data = result_resp.json()
                    
                    if result_data.get("status") == 0:
                        # Not ready yet
                        continue
                    elif result_data.get("status") == 1:
                        # Success
                        token = result_data.get("request")
                        self.logger.info("twocaptcha_solved", captcha_id=captcha_id)
                        return token
                    else:
                        # Error
                        self.logger.warning("twocaptcha_error", result=result_data)
                        return None
                
                self.logger.warning("twocaptcha_timeout", captcha_id=captcha_id)
                return None
                
        except Exception as exc:
            self.logger.warning("twocaptcha_failed", error=str(exc))
            return None

    async def _try_twocaptcha_v3(self, site_key: str, page_url: str, action: str = "submit") -> str | None:
        """Solve reCAPTCHA v3 (invisible) using 2Captcha"""
        if not self.twocaptcha_key:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                # Submit captcha with recaptchaV3 method
                submit_resp = await client.post(
                    "http://2captcha.com/api/upload",
                    data={
                        "key": self.twocaptcha_key,
                        "method": "userrecaptcha",
                        "googlekey": site_key,
                        "pageurl": page_url,
                        "version": "v3",
                        "action": action,
                        "min_score": "0.3",
                    },
                )
                submit_resp.raise_for_status()
                response_text = submit_resp.text
                
                if "ERROR" in response_text:
                    self.logger.warning("twocaptcha_v3_submit_error", response=response_text)
                    return None
                
                # Extract captcha ID
                captcha_id = response_text.split("|")[1] if "|" in response_text else None
                if not captcha_id:
                    self.logger.warning("twocaptcha_v3_no_captcha_id", response=response_text)
                    return None
                
                # Poll for result
                for attempt in range(60):  # Poll for up to 5 minutes
                    await asyncio.sleep(5)
                    
                    result_resp = await client.get(
                        "http://2captcha.com/api/res",
                        params={
                            "key": self.twocaptcha_key,
                            "action": "get",
                            "captchaid": captcha_id,
                            "json": 1,
                        },
                    )
                    result_resp.raise_for_status()
                    result_data = result_resp.json()
                    
                    if result_data.get("status") == 0:
                        # Not ready yet
                        continue
                    elif result_data.get("status") == 1:
                        # Success
                        token = result_data.get("request")
                        self.logger.info("twocaptcha_v3_solved", captcha_id=captcha_id)
                        return token
                    else:
                        # Error
                        self.logger.warning("twocaptcha_v3_error", result=result_data)
                        return None
                
                self.logger.warning("twocaptcha_v3_timeout", captcha_id=captcha_id)
                return None
                
        except Exception as exc:
            self.logger.warning("twocaptcha_v3_failed", error=str(exc))
            return None

    async def detect_and_solve(self, page: Any, page_url: str) -> bool:
        """Detect and solve captcha on page (legacy method)"""
        try:
            recaptcha = await page.query_selector(".g-recaptcha")
            if recaptcha:
                site_key = await recaptcha.get_attribute("data-sitekey")
                if site_key and (self.nopecha_key or self.azcaptcha_key):
                    solution = await self.solve_recaptcha(site_key, page_url)
                    if solution:
                        await page.evaluate(
                            """
                            (token) => {
                                const el = document.getElementById('g-recaptcha-response');
                                if (el) { el.value = token; el.innerHTML = token; }
                                if (window.__recaptcha_callback) { window.__recaptcha_callback(); }
                            }
                            """,
                            solution,
                        )
                        await page.wait_for_timeout(2000)
                        return True
            return True  # Return True even if captcha not solved - don't block
        except Exception as e:
            self.logger.warning("detect_and_solve_failed", error=str(e))
            return True  # Don't block on errors
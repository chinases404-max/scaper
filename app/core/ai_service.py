from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from app.config import settings
from app.services.logger import LoggerService


PROMPT_TEMPLATE = """
You are an expert at analyzing job application forms. Analyze the HTML and return ONLY valid JSON.

CRITICAL RULES:

Output ONLY valid JSON. No other text.

ALL keys in double quotes: "key": "value"

ALL string values in double quotes

No trailing commas

No comments

For OLX specifically:

Apply button is a link: <a data-testid='job-ad-apply-form-btn'>

Action type: "redirect" (not "click")

The form is on a separate page after clicking

Use this exact structure:

{
"apply_button": {
"selector": "a[data-testid='job-ad-apply-form-btn']",
"action": "redirect",
"redirect_url": null
},
"form": {
"exists": true,
"container": null,
"fields": [
{
"name": "message",
"selector": "textarea",
"type": "text",
"required": false,
"placeholder": "Wiadomość"
}
],
"submit_button": {
"selector": "button[type='submit']"
}
},
"external": {
"is_external": false,
"url": null,
"site_type": "other"
},
"confidence": 0.95
}

HTML to analyze (first 15000 chars):
{html}
""".strip()


SEARCH_PROMPT_TEMPLATE = """
Jestes ekspertem ekstrakcji list ogloszen pracy.
Przeanalizuj HTML listy ofert i zwroc TYLKO poprawny JSON z selektorami CSS.

WYMAGANE: Selektory muszą być WYŁĄCZNIE w formacie CSS. NIGDY nie używaj:
- Scrapy syntax (::attr, .extract(), .getall())
- XPath syntax (//, @, [contains], /text())
- Pseudo-elementy funkcyjne (::attr, ::text)

PRZYKŁADY POPRAWNYCH selektorów CSS:
- a[href*='/oferta/']           (link zawierający /oferta/)
- a.offer-title                 (tag + klasa)
- div[data-id]                  (tag + atrybut data-*)
- .listing a[href]              (klasa + nested tag)
- article > a                   (kombinacja tag)

PRZYKŁADY NIEPOPRAWNYCH (NIE WOLNO):
- .offer-title a::attr(href)    (BŁĄD: ::attr jest składnią Scrapy)
- .offer-title a/@href          (BŁĄD: /@ jest XPath)
- //a[contains(href, '/oferta/')] (BŁĄD: // jest XPath)

Zwracany format JSON:
{
    "listing_link_selector": "CSS selector string - musi znajdować linki do ofert",
    "next_page_selector": "CSS selector string or null",
    "confidence": 0.85
}

Zasady selekcji:
- listing_link_selector: znalezienie WSZYSTKICH linków bezpośrednio do ofert pracy
- dla OLX preferuj href zawierające '/oferta/praca/' (to są oferty)
- dla OLX unikaj selektorów łapiących strony kategorii '/praca/' (np. /praca/, /praca/montaz-serwis/)
- dla OLX NIE buduj selektora z całym aktualnym adresem URL strony listy; selektor ma być ogólny i stabilny
- dla OLX preferowany stabilny selector: a[href*='/oferta/praca/']
- unikać fragmentów typu '/offer/' oraz ścieżek zależnych od konkretnego miasta/profesji
- listing_link_selector powinien być prosty i niezawodny, zwracający setki linków
- unikaj selektorów lapacych menu, stopke, karuzelę lub reklamy
- preferuj selektory data-*, id lub unikalne klasy bez sufixów losowych
- jeśli nie ma clearu next_page_selector, zwróć null - nie zgaduj!

HTML (first 15000 chars):
{html}
""".strip()


class AIServiceError(Exception):
        pass


class AIService:
    def __init__(self) -> None:
        self.api_key = os.getenv("SILICONFLOW_API_KEY", settings.siliconflow_api_key or "")
        self.base_url = os.getenv("SILICONFLOW_BASE_URL", settings.siliconflow_base_url)
        self.model = os.getenv("SILICONFLOW_MODEL", settings.siliconflow_model)
        self.timeout = int(os.getenv("AI_TIMEOUT_SEC", str(settings.ai_timeout_sec)))
        self.logger = LoggerService("auto_apply.ai")
        self.logger.debug(
            "ai_service_initialized",
            has_api_key=bool(self.api_key),
            base_url=self.base_url,
            model=self.model,
            timeout_sec=self.timeout,
        )

    def _exc_text(self, exc: Exception) -> str:
        text = str(exc).strip()
        if text:
            return text
        return f"{exc.__class__.__name__}: {repr(exc)}"

    async def analyze_job_page(self, html: str) -> dict[str, Any]:
        prompt = PROMPT_TEMPLATE.replace("{html}", html[:15000])
        try:
            parsed = await self._run_json_prompt(prompt)
            return self._sanitize_template(parsed)
        except AIServiceError as exc:
            # If AI fails to generate a valid template, use sensible OLX defaults
            # instead of failing completely
            self.logger.warning(
                "ai_job_page_analysis_failed_using_defaults",
                error=str(exc)[:100],
            )
            return self._get_olx_fallback_template()

    def _get_olx_fallback_template(self) -> dict[str, Any]:
        return {
            "apply_button": {
                "selector": "a[data-testid='job-ad-apply-form-btn']",
                "action": "click",
                "redirect_url": None,
            },
            "form": {
                "exists": True,
                "container": None,
                "fields": [
                    {
                        "name": "message",
                        "selector": "textarea",
                        "type": "text",
                        "required": True,
                        "placeholder": "Wiadomość",
                    }
                ],
                "submit_button": {"selector": "button[type='submit']"},
            },
            "external": {
                "is_external": False,
                "url": None,
                "site_type": "other",
            },
            "confidence": 0.60,
        }

    async def fix_broken_selectors(self, html: str, template: dict[str, Any], broken_fields: list[str]) -> dict[str, Any]:
        prompt = (
            "You must fix only the broken selectors in this JSON template. "
            f"Broken fields: {broken_fields}. Keep non-broken fields unchanged.\n"
            f"Current template JSON:\n{json.dumps(template)}\n"
            f"HTML (first 15000 chars):\n{html[:15000]}"
        )
        return await self._run_json_prompt(prompt)

    async def analyze_search_list_page(self, html: str) -> dict[str, Any]:
        prompt = SEARCH_PROMPT_TEMPLATE.replace("{html}", html[:15000])
        try:
            parsed = await self._run_json_prompt(prompt)
            listing_selector = str(parsed.get("listing_link_selector") or "").strip()
            if not listing_selector:
                raise AIServiceError("ai_missing_listing_link_selector")
            return {
                "listing_link_selector": listing_selector,
                "next_page_selector": parsed.get("next_page_selector"),
                "confidence": float(parsed.get("confidence", 0.0)),
            }
        except AIServiceError as exc:
            # Keep pipeline alive on transient AI issues for OLX listing pages.
            self.logger.warning("search_list_ai_failed_using_fallback", error=self._exc_text(exc)[:180])
            return {
                "listing_link_selector": "a[href*='/oferta/praca/']",
                "next_page_selector": None,
                "confidence": 0.5,
                "filters_hint": ["fallback"],
            }

    async def _run_json_prompt(self, prompt: str) -> dict[str, Any]:
        if not self.api_key:
            self.logger.error("ai_api_key_missing")
            raise AIServiceError("siliconflow_api_key_missing")
        
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        }
        
        retry_count = 0
        max_retries = 2
        
        while retry_count <= max_retries:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(self.base_url, headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
                    content = data["choices"][0]["message"]["content"]
                    return self._extract_json(content)
            except AIServiceError as exc:
                # Retry when the model returns malformed JSON or no JSON payload
                if ("invalid_json" in str(exc) or "json_not_found" in str(exc)) and retry_count < max_retries:
                    retry_count += 1
                    self.logger.debug(
                        "ai_json_invalid_retrying",
                        attempt=retry_count,
                        max_retries=max_retries,
                        error=str(exc)[:100],
                    )
                    continue
                raise
            except Exception as exc:
                status_code = None
                if hasattr(exc, "response") and exc.response is not None:
                    status_code = exc.response.status_code
                error_text = self._exc_text(exc)
                if retry_count < max_retries:
                    retry_count += 1
                    self.logger.warning(
                        "ai_api_retrying",
                        attempt=retry_count,
                        max_retries=max_retries,
                        error=error_text[:180],
                        status_code=status_code,
                    )
                    continue
                self.logger.error("ai_api_error", error=error_text[:180], status_code=status_code)
                raise AIServiceError(f"ai_api_error: {error_text[:180]}") from exc

    def _extract_json(self, text: str) -> dict[str, Any]:
        # Find JSON in text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise AIServiceError("ai_response_json_not_found")

        json_str = match.group(0)

        # Fix unquoted keys
        json_str = re.sub(r'([{,])\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', json_str)

        # Remove trailing commas
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            # Log and raise
            self.logger.error("json_parse_failed", error=str(e), json_preview=json_str[:500])
            raise AIServiceError(f"ai_response_invalid_json: {e}") from e

    def _sanitize_template(self, data: dict[str, Any]) -> dict[str, Any]:
        base = self._fallback_template()
        if not isinstance(data, dict):
            return base
        merged = {
            "apply_button": data.get("apply_button", base["apply_button"]),
            "form": data.get("form", base["form"]),
            "external": data.get("external", base["external"]),
            "confidence": float(data.get("confidence", base["confidence"])),
        }
        if not isinstance(merged["form"].get("fields"), list):
            merged["form"]["fields"] = []
        return merged

    @staticmethod
    def _fallback_template() -> dict[str, Any]:
        return {
            "apply_button": {"selector": "button[type='submit'], a[href*='apply']", "action": "click", "redirect_url": None},
            "form": {
                "exists": True,
                "container": "form",
                "fields": [],
                "submit_button": {"selector": "button[type='submit'], input[type='submit']"},
            },
            "external": {"is_external": False, "url": None, "site_type": "other"},
            "confidence": 0.4,
        }


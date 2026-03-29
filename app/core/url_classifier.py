from __future__ import annotations

from urllib.parse import urlparse


KNOWN_EXTERNAL = {
    "linkedin.com": "linkedin",
    "goldenline.pl": "goldenline",
}


def _base_domain(domain: str) -> str:
    parts = domain.lower().split(".")
    if len(parts) < 2:
        return domain.lower()
    return ".".join(parts[-2:])


def classify_url(url: str, internal_domain: str) -> dict:
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        if not domain:
            return {"classification": "unknown", "is_external": False, "domain": None, "site_type": "other"}

        if _base_domain(domain) == _base_domain(internal_domain):
            return {"classification": "internal", "is_external": False, "domain": domain, "site_type": "internal"}

        for known, site_type in KNOWN_EXTERNAL.items():
            if known in domain:
                return {"classification": "external_known", "is_external": True, "domain": domain, "site_type": site_type}

        return {"classification": "external_unknown", "is_external": True, "domain": domain, "site_type": "other"}
    except Exception:
        return {"classification": "unknown", "is_external": False, "domain": None, "site_type": "other"}


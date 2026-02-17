from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from app.infrastructure.discovery.models import DiscoveryResult

SMARTRECRUITERS_COMPANY_FROM_API = re.compile(
    r"api\.smartrecruiters\.com/v1/companies/([^/\"'?#]+)/postings",
    re.IGNORECASE,
)
SMARTRECRUITERS_COMPANY_FROM_JOBS = re.compile(
    r"jobs\.smartrecruiters\.com/([^/\"'?#]+)",
    re.IGNORECASE,
)
SMARTRECRUITERS_COMPANY_FROM_JSON = re.compile(
    r'companyIdentifier["\']?\s*[:=]\s*["\']([^"\']+)["\']',
    re.IGNORECASE,
)


def detect_smartrecruiters(human_url: str, final_url: str, html: str) -> DiscoveryResult | None:
    company = _find_company_identifier(final_url=final_url, html=html)
    if not company:
        return None

    base_url = f"https://api.smartrecruiters.com/v1/companies/{company}/postings"
    config = {
        "company_identifier": company,
        "human_url": human_url,
        "base_url_machine": base_url,
    }
    return DiscoveryResult(
        ok=True,
        kind="SMARTRECRUITERS",
        base_url=base_url,
        config_json=json.dumps(config, ensure_ascii=True, separators=(",", ":")),
        suggested_name=f"{company} Careers",
        confidence=0.95,
        evidence=f"Detected SmartRecruiters company_identifier={company}.",
        error=None,
    )


def _find_company_identifier(final_url: str, html: str) -> str:
    for regex in (
        SMARTRECRUITERS_COMPANY_FROM_API,
        SMARTRECRUITERS_COMPANY_FROM_JOBS,
        SMARTRECRUITERS_COMPANY_FROM_JSON,
    ):
        match = regex.search(final_url)
        if match:
            return match.group(1).strip()

    for regex in (
        SMARTRECRUITERS_COMPANY_FROM_API,
        SMARTRECRUITERS_COMPANY_FROM_JOBS,
        SMARTRECRUITERS_COMPANY_FROM_JSON,
    ):
        match = regex.search(html)
        if match:
            return match.group(1).strip()

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["a", "script"]):
        candidate = str(tag.get("href") or tag.get("src") or "").strip()
        if not candidate:
            continue
        for regex in (SMARTRECRUITERS_COMPANY_FROM_API, SMARTRECRUITERS_COMPANY_FROM_JOBS):
            match = regex.search(candidate)
            if match:
                return match.group(1).strip()
    return ""

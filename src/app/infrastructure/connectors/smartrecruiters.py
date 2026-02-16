from __future__ import annotations

import json
from typing import Any, Optional

import requests
from bs4 import BeautifulSoup

from app.domain.job_posting import JobPosting
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow

DEFAULT_LIMIT = 100
DEFAULT_MAX_PAGES = 20
API_BASE = "https://api.smartrecruiters.com/v1/companies"


def list_postings(source: SourceRow) -> list[dict[str, Any]]:
    config = _config(source)
    company_identifier = _company_identifier(config)
    base_url = f"{API_BASE}/{company_identifier}/postings"

    limit = _safe_int(config.get("limit"), DEFAULT_LIMIT)
    limit = max(1, min(limit, 100))
    max_pages = _safe_int(config.get("max_pages"), DEFAULT_MAX_PAGES)
    max_pages = max(1, max_pages)

    headers = _headers(config)
    query = str(config.get("query") or "").strip()

    postings: list[dict[str, Any]] = []
    offset = 0
    page = 0
    while page < max_pages:
        params = {"limit": limit, "offset": offset}
        if query:
            params["q"] = query

        response = requests.get(base_url, params=params, headers=headers, timeout=30)
        response.raise_for_status()

        payload = response.json() if response.content else {}
        items = list(payload.get("content") or [])
        postings.extend(items)

        if len(items) < limit:
            break

        total_found = payload.get("totalFound")
        offset += limit
        if isinstance(total_found, int) and offset >= total_found:
            break

        page += 1

    return postings


def get_posting_detail(
    source: SourceRow,
    posting_id: Optional[str] = None,
    ref: Optional[str] = None,
) -> dict[str, Any]:
    config = _config(source)
    company_identifier = _company_identifier(config)
    resolved_id = str(posting_id or ref or "").strip()
    if not resolved_id:
        return {}

    headers = _headers(config)
    detail_url = f"{API_BASE}/{company_identifier}/postings/{resolved_id}"
    response = requests.get(detail_url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json() if response.content else {}


def fetch(source: SourceRow) -> list[dict[str, Any]]:
    return list_postings(source)


def parse(raw: Any, source: SourceRow) -> list[JobPosting]:
    postings = list(raw or [])
    config = _config(source)
    company_identifier = _company_identifier(config)

    jobs: list[JobPosting] = []
    for posting in postings:
        posting_id = str(posting.get("id") or posting.get("ref") or "").strip()
        detail: dict[str, Any] = {}
        if posting_id:
            try:
                detail = get_posting_detail(source, posting_id=posting_id)
            except requests.RequestException:
                detail = {}

        normalized = _normalize_posting(
            source=source,
            company_identifier=company_identifier,
            posting=posting,
            detail=detail,
        )
        if normalized is not None:
            jobs.append(normalized)
    return jobs


def _normalize_posting(
    source: SourceRow,
    company_identifier: str,
    posting: dict[str, Any],
    detail: dict[str, Any],
) -> Optional[JobPosting]:
    payload = detail or posting
    external_id = str(payload.get("id") or posting.get("id") or payload.get("ref") or "").strip()
    title = str(payload.get("name") or posting.get("name") or "").strip()
    if not title:
        return None

    organization = _organization_name(payload) or source.name
    location = _location_text(payload) or "Unknown"
    apply_url = _apply_url(payload, posting) or source.base_url
    posting_date = _date_only(str(payload.get("releasedDate") or posting.get("releasedDate") or "").strip())
    description_text = _description_text(payload) or title

    return JobPosting(
        external_id=external_id or f"sr|{company_identifier}|{title}",
        title=title,
        organization=organization,
        location=location,
        is_remote=bool(payload.get("location", {}).get("remote")),
        is_hybrid=False,
        posting_date=posting_date,
        apply_url=apply_url,
        description_text=description_text,
    )


def _organization_name(payload: dict[str, Any]) -> str:
    company = payload.get("company")
    if isinstance(company, dict):
        name = str(company.get("name") or "").strip()
        if name:
            return name
    creator = payload.get("creator")
    if isinstance(creator, dict):
        name = str(creator.get("name") or "").strip()
        if name:
            return name
    return ""


def _location_text(payload: dict[str, Any]) -> str:
    location = payload.get("location")
    if not isinstance(location, dict):
        return ""
    parts = [
        str(location.get("city") or "").strip(),
        str(location.get("region") or "").strip(),
        str(location.get("country") or location.get("countryCode") or "").strip(),
    ]
    parts = [part for part in parts if part]
    return ", ".join(parts)


def _apply_url(payload: dict[str, Any], listing: dict[str, Any]) -> str:
    candidates = [
        payload.get("applyUrl"),
        payload.get("postingUrl"),
        payload.get("ref"),
        listing.get("applyUrl"),
        listing.get("postingUrl"),
        listing.get("ref"),
    ]
    for candidate in candidates:
        text = str(candidate or "").strip()
        if text:
            return text
    return ""


def _description_text(payload: dict[str, Any]) -> str:
    job_ad = payload.get("jobAd")
    if not isinstance(job_ad, dict):
        return ""
    sections = job_ad.get("sections")
    if not isinstance(sections, list):
        return ""

    parts: list[str] = []
    for section in sections:
        if not isinstance(section, dict):
            continue
        text = str(section.get("text") or "").strip()
        if text:
            parts.append(BeautifulSoup(text, "html.parser").get_text(" ", strip=True))
    return "\n\n".join([part for part in parts if part])


def _date_only(value: str) -> Optional[str]:
    if len(value) >= 10 and value[4:5] == "-" and value[7:8] == "-":
        return value[:10]
    return None


def _config(source: SourceRow) -> dict[str, Any]:
    raw = str(source.config_json or "{}").strip() or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _company_identifier(config: dict[str, Any]) -> str:
    company_identifier = str(config.get("company_identifier") or "").strip()
    if not company_identifier:
        raise ValueError("SMARTRECRUITERS source requires config_json.company_identifier")
    return company_identifier


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _headers(config: dict[str, Any]) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    smarttoken = str(config.get("smarttoken") or "").strip()
    if smarttoken:
        headers["X-SmartToken"] = smarttoken
    return headers

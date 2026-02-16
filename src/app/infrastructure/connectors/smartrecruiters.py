from __future__ import annotations

import json
import re
from typing import Any, Optional

import requests
from bs4 import BeautifulSoup

from app.domain.job_posting import JobPosting
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow

DEFAULT_LIMIT = 100
DEFAULT_MAX_PAGES = 20
API_BASE = "https://api.smartrecruiters.com/v1/companies"
POSTING_ID_PATTERN = re.compile(r"/(\d{6,})")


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
    resolved_id = _resolve_posting_id(posting_id=posting_id, ref=ref)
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
        posting_id = _resolve_posting_id(
            posting_id=posting.get("id"),
            ref=posting.get("ref"),
        )
        detail: dict[str, Any] = {}
        if posting_id:
            try:
                detail = get_posting_detail(
                    source,
                    posting_id=posting_id,
                    ref=posting.get("ref"),
                )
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
    description_url = _description_url(payload, posting) or apply_url
    posting_date = _date_only(str(payload.get("releasedDate") or posting.get("releasedDate") or "").strip())
    description_text = _description_html(payload) or _description_html(posting)
    if not description_text or _looks_like_short_placeholder(description_text, title):
        description_text = _description_html_from_posting_url(source, description_url) or description_text
    if not description_text:
        description_text = description_url or title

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


def _description_url(payload: dict[str, Any], listing: dict[str, Any]) -> str:
    # Prefer the public posting page URL for "description URL" use-cases.
    candidates = [
        payload.get("postingUrl"),
        listing.get("postingUrl"),
        payload.get("ref"),
        listing.get("ref"),
        payload.get("applyUrl"),
        listing.get("applyUrl"),
    ]
    for candidate in candidates:
        text = str(candidate or "").strip()
        if text:
            return text
    return ""


def _description_text(payload: dict[str, Any]) -> str:
    # Most complete source when available.
    job_ad = payload.get("jobAd")
    parts: list[str] = []
    if isinstance(job_ad, dict):
        parts.extend(_extract_section_text(job_ad.get("sections")))

    # Fallback fields seen in several SmartRecruiters payload variants.
    for key in (
        "description",
        "jobDescription",
        "qualifications",
        "responsibilities",
        "additionalInformation",
    ):
        text = _html_to_text(payload.get(key))
        if text:
            parts.append(text)

    unique_parts: list[str] = []
    seen: set[str] = set()
    for part in parts:
        normalized = " ".join(part.split())
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_parts.append(part)
    return "\n\n".join(unique_parts)


def _description_html(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    job_ad = payload.get("jobAd")
    if isinstance(job_ad, dict):
        parts.extend(_extract_section_html(job_ad.get("sections")))

    for key in (
        "description",
        "jobDescription",
        "qualifications",
        "responsibilities",
        "additionalInformation",
    ):
        text = str(payload.get(key) or "").strip()
        if text:
            parts.append(text)

    unique_parts: list[str] = []
    seen: set[str] = set()
    for part in parts:
        normalized = " ".join(_html_to_text(part).split())
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_parts.append(part.strip())
    return "\n\n".join(unique_parts)


def _extract_section_text(sections: Any) -> list[str]:
    parts: list[str] = []
    if isinstance(sections, list):
        for section in sections:
            if isinstance(section, dict):
                # Typical: {"title": "...", "text": "<p>...</p>"}
                text = _html_to_text(section.get("text"))
                if text:
                    parts.append(text)
                # Some payloads embed nested section maps.
                for value in section.values():
                    if isinstance(value, (dict, list)):
                        parts.extend(_extract_section_text(value))
    elif isinstance(sections, dict):
        for value in sections.values():
            if isinstance(value, dict):
                text = _html_to_text(value.get("text"))
                if text:
                    parts.append(text)
            if isinstance(value, (dict, list)):
                parts.extend(_extract_section_text(value))
    return parts


def _extract_section_html(sections: Any) -> list[str]:
    parts: list[str] = []
    if isinstance(sections, list):
        for section in sections:
            if isinstance(section, dict):
                raw_html = str(section.get("text") or "").strip()
                if raw_html:
                    parts.append(raw_html)
                for value in section.values():
                    if isinstance(value, (dict, list)):
                        parts.extend(_extract_section_html(value))
    elif isinstance(sections, dict):
        for value in sections.values():
            if isinstance(value, dict):
                raw_html = str(value.get("text") or "").strip()
                if raw_html:
                    parts.append(raw_html)
            if isinstance(value, (dict, list)):
                parts.extend(_extract_section_html(value))
    return parts


def _html_to_text(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return BeautifulSoup(text, "html.parser").get_text(" ", strip=True)


def _description_html_from_posting_url(source: SourceRow, url: str) -> str:
    target = str(url or "").strip()
    if not target:
        return ""
    try:
        response = requests.get(target, headers=_headers(_config(source)), timeout=30)
        response.raise_for_status()
    except requests.RequestException:
        return ""

    html_doc = str(response.text or "")
    if not html_doc:
        return ""

    soup = BeautifulSoup(html_doc, "html.parser")

    # Preferred: structured data usually carries the full rendered description.
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        parsed = _try_load_json(script.string or script.get_text() or "")
        description = _find_description_in_json(parsed)
        if description:
            return description

    # Fallback: common container classes used by posting pages.
    for selector in (
        ".jobad-description",
        ".job-description",
        "[data-test='job-description']",
        "[data-testid='job-description']",
    ):
        node = soup.select_one(selector)
        if node:
            return str(node)

    # Final fallback: keep plain text summary from body.
    text = soup.get_text(" ", strip=True)
    return text[:4000] if text else ""


def _try_load_json(raw: str) -> Any:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _find_description_in_json(payload: Any) -> str:
    if isinstance(payload, list):
        for item in payload:
            description = _find_description_in_json(item)
            if description:
                return description
        return ""

    if isinstance(payload, dict):
        payload_type = str(payload.get("@type") or payload.get("type") or "").lower()
        if payload_type == "jobposting":
            text = str(payload.get("description") or "").strip()
            if text:
                return text

        for value in payload.values():
            description = _find_description_in_json(value)
            if description:
                return description

    return ""


def _looks_like_short_placeholder(description_html: str, title: str) -> bool:
    description_text = _html_to_text(description_html)
    title_text = " ".join(str(title or "").split())
    return (
        not description_text
        or len(description_text) < 80
        or description_text.strip().lower() == title_text.strip().lower()
    )


def _resolve_posting_id(posting_id: Any, ref: Any) -> str:
    direct = str(posting_id or "").strip()
    if direct:
        return direct

    ref_text = str(ref or "").strip()
    if not ref_text:
        return ""

    # SmartRecruiters URLs often contain a numeric posting ID segment.
    match = POSTING_ID_PATTERN.search(ref_text)
    if match:
        return match.group(1)
    return ref_text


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

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from html import unescape
from typing import Any, Optional
from urllib.parse import parse_qs, parse_qsl, urlencode, urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup, Tag

from app.domain.job_posting import JobPosting
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow

DEFAULT_MAX_PAGES = 10
DEFAULT_MAX_DETAIL_FETCH = 200
DEFAULT_USER_AGENT = "LocalJobAggregator/njoyn-xweb"
FIELD_LABELS = {
    "job number": "job_number",
    "job title": "job_title",
    "job type": "job_type",
    "location": "location",
    "date posted": "date_posted",
    "closing date": "closing_date",
}


@dataclass(frozen=True)
class RemotePostingStub:
    detail_url: str
    title_hint: str
    external_id_hint: str


def fetch(source: SourceRow) -> str:
    return fetch_list(source)


def parse(raw: Any, source: SourceRow) -> list[JobPosting]:
    raw_html = str(raw or "")
    stubs = parse_list(raw_html, source)
    all_stubs = _collect_paginated_stubs(raw_html=raw_html, source=source, first_page_stubs=stubs)

    limit = _max_detail_fetch(source)
    jobs: list[JobPosting] = []
    for stub in all_stubs[:limit]:
        try:
            detail_html = fetch_detail(source, stub)
        except requests.RequestException:
            continue
        job = normalize(stub, detail_html, source)
        if job is not None:
            jobs.append(job)
    return jobs


def fetch_list(source: SourceRow) -> str:
    response = requests.get(source.base_url, headers=_headers(source), timeout=30)
    response.raise_for_status()
    html = str(response.text or "")
    _raise_if_bot_challenge(
        html=html,
        url=str(response.url or source.base_url),
        source_url=source.base_url,
    )
    return html


def parse_list(raw_html: str, source: SourceRow) -> list[RemotePostingStub]:
    raw_text = str(raw_html or "")
    soup = BeautifulSoup(raw_text, "html.parser")
    stubs: list[RemotePostingStub] = []
    seen: set[str] = set()

    for link in soup.find_all("a"):
        href = str(link.get("href") or "").strip()
        if not href:
            continue
        detail_url = urljoin(source.base_url, href)
        if not _looks_like_detail_url(detail_url):
            continue
        if detail_url in seen:
            continue
        seen.add(detail_url)

        stubs.append(
            RemotePostingStub(
                detail_url=detail_url,
                title_hint=_clean_text(link.get_text(" ", strip=True)),
                external_id_hint=_job_id_from_url(detail_url),
            )
        )

    if stubs:
        return stubs

    # Fallback for xweb pages where links are embedded in onclick/script text.
    for detail_url in _extract_detail_urls_from_html(raw_text=raw_text, base_url=source.base_url):
        if detail_url in seen:
            continue
        seen.add(detail_url)
        stubs.append(
            RemotePostingStub(
                detail_url=detail_url,
                title_hint="",
                external_id_hint=_job_id_from_url(detail_url),
            )
        )
    return stubs


def fetch_detail(source: SourceRow, stub: RemotePostingStub) -> str:
    response = requests.get(stub.detail_url, headers=_headers(source), timeout=30)
    response.raise_for_status()
    html = str(response.text or "")
    _raise_if_bot_challenge(
        html=html,
        url=str(response.url or stub.detail_url),
        source_url=stub.detail_url,
    )
    return html


def normalize(stub: RemotePostingStub, detail_html: str, source: SourceRow) -> Optional[JobPosting]:
    soup = BeautifulSoup(str(detail_html or ""), "html.parser")
    fields = _extract_fields(soup)

    external_id = (
        _clean_text(fields.get("job_number", ""))
        or _job_id_from_url(stub.detail_url)
        or _clean_text(stub.external_id_hint)
    )
    title = (
        _clean_text(fields.get("job_title", ""))
        or _extract_title(soup)
        or _clean_text(stub.title_hint)
    )
    if not title:
        return None

    location = _clean_text(fields.get("location", "")) or "Unknown"
    posting_date = _normalize_date(fields.get("date_posted"))
    apply_url = _find_apply_url(soup, stub.detail_url) or stub.detail_url
    description = _extract_description_html(soup, fields) or apply_url
    clid = _clid_from_urls(source.base_url, stub.detail_url)

    canonical_hash_key = ""
    if external_id:
        canonical_hash_key = f"njoyn|{clid}|{external_id}"

    return JobPosting(
        external_id=external_id or stub.detail_url,
        title=title,
        organization=source.name,
        location=location,
        is_remote="remote" in description.lower() or "remote" in title.lower(),
        is_hybrid="hybrid" in description.lower() or "hybrid" in title.lower(),
        posting_date=posting_date,
        apply_url=apply_url,
        description_text=description,
        canonical_hash_key=canonical_hash_key or None,
    )


def _collect_paginated_stubs(
    raw_html: str,
    source: SourceRow,
    first_page_stubs: list[RemotePostingStub],
) -> list[RemotePostingStub]:
    max_pages = _max_pages(source)
    if max_pages <= 1:
        return first_page_stubs

    seen_details = {stub.detail_url for stub in first_page_stubs}
    merged = list(first_page_stubs)
    page_urls = _listing_page_urls(raw_html=raw_html, base_url=source.base_url)
    fetched_pages = 1

    for page_url in page_urls:
        if fetched_pages >= max_pages:
            break
        try:
            response = requests.get(page_url, headers=_headers(source), timeout=30)
            response.raise_for_status()
        except requests.RequestException:
            continue
        page_html = str(response.text or "")
        _raise_if_bot_challenge(
            html=page_html,
            url=str(response.url or page_url),
            source_url=page_url,
        )
        fetched_pages += 1
        page_stubs = parse_list(page_html, source)
        for stub in page_stubs:
            if stub.detail_url in seen_details:
                continue
            seen_details.add(stub.detail_url)
            merged.append(stub)

    return merged


def _listing_page_urls(raw_html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(str(raw_html or ""), "html.parser")
    urls: list[str] = []
    seen: set[str] = set()

    for link in soup.find_all("a"):
        href = str(link.get("href") or "").strip()
        if not href:
            continue
        absolute = urljoin(base_url, href)
        if not _looks_like_listing_url(absolute):
            continue
        normalized = _normalized_listing_url(absolute)
        if normalized in seen:
            continue
        seen.add(normalized)
        urls.append(normalized)
    return urls


def _extract_fields(soup: BeautifulSoup) -> dict[str, str]:
    values: dict[str, str] = {}

    for row in soup.find_all("tr"):
        cells = row.find_all(["th", "td"])
        if len(cells) < 2:
            continue
        label = _clean_text(cells[0].get_text(" ", strip=True)).lower().rstrip(":")
        key = FIELD_LABELS.get(label)
        if not key:
            continue
        values[key] = _clean_text(cells[1].get_text(" ", strip=True))

    if len(values) >= 4:
        return values

    full_text = soup.get_text("\n", strip=True)
    for label, key in FIELD_LABELS.items():
        if key in values:
            continue
        match = re.search(
            rf"{re.escape(label)}\s*:?\s*(.+?)(?:\n|$)",
            full_text,
            re.IGNORECASE,
        )
        if match:
            values[key] = _clean_text(match.group(1))
    return values


def _extract_title(soup: BeautifulSoup) -> str:
    for selector in ("h1", "h2", "title"):
        node = soup.select_one(selector)
        if node:
            text = _clean_text(node.get_text(" ", strip=True))
            if text and text.lower() not in {"job details", "job listing"}:
                return text
    return ""


def _extract_description_html(soup: BeautifulSoup, fields: dict[str, str]) -> str:
    for selector in (
        "#JobDescription",
        "#jobdescription",
        ".job-description",
        ".description",
        "[id*='Description']",
    ):
        node = soup.select_one(selector)
        if node:
            rendered = str(node).strip()
            if rendered:
                return rendered

    description_start = _find_heading_node(soup, ("job description", "description", "responsibilities"))
    if description_start is not None:
        parts: list[str] = []
        for sibling in description_start.next_siblings:
            if isinstance(sibling, Tag):
                sibling_text = _clean_text(sibling.get_text(" ", strip=True)).lower()
                if sibling.name in {"h1", "h2", "h3", "h4"} and sibling_text:
                    break
                rendered = str(sibling).strip()
                if rendered:
                    parts.append(rendered)
        if parts:
            return "\n".join(parts)

    text = _clean_text(soup.get_text("\n", strip=True))
    for value in fields.values():
        field_value = _clean_text(value)
        if field_value:
            text = text.replace(field_value, "")
    return text[:8000].strip()


def _find_heading_node(soup: BeautifulSoup, labels: tuple[str, ...]) -> Optional[Tag]:
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "strong", "b"]):
        text = _clean_text(heading.get_text(" ", strip=True)).lower()
        if any(label in text for label in labels):
            return heading
    return None


def _find_apply_url(soup: BeautifulSoup, fallback: str) -> str:
    for link in soup.find_all("a"):
        text = _clean_text(link.get_text(" ", strip=True)).lower()
        if "apply" not in text:
            continue
        href = str(link.get("href") or "").strip()
        if not href:
            continue
        return urljoin(fallback, href)
    return fallback


def _normalize_date(raw: Optional[str]) -> Optional[str]:
    text = _clean_text(str(raw or ""))
    if not text:
        return None
    try:
        return datetime.strptime(text, "%B %d, %Y").date().isoformat()
    except ValueError:
        return text


def _job_id_from_url(url: str) -> str:
    parsed = urlparse(str(url or ""))
    query = parse_qs(parsed.query, keep_blank_values=True)
    for key in query:
        if key.lower() == "jobid":
            value = query.get(key) or [""]
            return _clean_text(str(value[0] or ""))
    return ""


def _clid_from_urls(*urls: str) -> str:
    for url in urls:
        parsed = urlparse(str(url or ""))
        query = parse_qs(parsed.query, keep_blank_values=True)
        for key in query:
            if key.lower() == "clid":
                value = query.get(key) or [""]
                clid = _clean_text(str(value[0] or ""))
                if clid:
                    return clid
    return "unknown"


def _looks_like_detail_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    if "/xweb/xweb.asp" not in parsed.path.lower():
        return False
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() == "page" and value.lower() == "jobdetails":
            return True
    return _job_id_from_url(url) != ""


def _looks_like_listing_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    if "/xweb/xweb.asp" not in parsed.path.lower():
        return False
    query = parse_qs(parsed.query, keep_blank_values=True)
    for key, values in query.items():
        if key.lower() == "page" and any(str(v).lower() == "joblisting" for v in values):
            return True
    return False


def _normalized_listing_url(url: str) -> str:
    parsed = urlparse(url)
    cleaned = [(k, v) for (k, v) in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() != "page"]
    cleaned.insert(0, ("page", "joblisting"))
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", urlencode(cleaned), ""))


def _extract_detail_urls_from_html(raw_text: str, base_url: str) -> list[str]:
    text = unescape(str(raw_text or ""))
    patterns = (
        r"https?://[^\s\"'<>]*xweb\.asp\?[^\s\"'<>]*(?:page=jobdetails|Jobid=|jobid=)[^\s\"'<>]*",
        r"/[^\s\"'<>]*xweb\.asp\?[^\s\"'<>]*(?:page=jobdetails|Jobid=|jobid=)[^\s\"'<>]*",
        r"xweb\.asp\?[^\s\"'<>]*(?:page=jobdetails|Jobid=|jobid=)[^\s\"'<>]*",
    )
    found: list[str] = []
    seen: set[str] = set()
    for pattern in patterns:
        for match in re.findall(pattern, text, flags=re.IGNORECASE):
            cleaned = str(match).replace("\\/", "/").replace("&amp;", "&").strip()
            absolute = urljoin(base_url, cleaned)
            if not _looks_like_detail_url(absolute):
                continue
            if absolute in seen:
                continue
            seen.add(absolute)
            found.append(absolute)

    if found:
        return found

    # Some xweb variants embed only numeric Jobid values in JS handlers.
    for jobid in _extract_jobids_from_html(text):
        absolute = _build_detail_url_from_jobid(base_url=base_url, jobid=jobid)
        if absolute in seen:
            continue
        seen.add(absolute)
        found.append(absolute)
    return found


def _extract_jobids_from_html(text: str) -> list[str]:
    patterns = (
        r"(?:[?&]jobid=)(\d{3,})",
        r"(?:jobid|Jobid|JobID)\s*[:=]\s*[\"']?(\d{3,})",
        r"(?:OpenJob|openJob|JobDetails|jobDetails)\s*\(\s*[\"']?(\d{3,})",
        r"(?:postingId|postingID)\s*[:=]\s*[\"']?(\d{3,})",
    )
    ids: list[str] = []
    seen: set[str] = set()
    for pattern in patterns:
        for match in re.findall(pattern, text, flags=re.IGNORECASE):
            jobid = str(match).strip()
            if not jobid or jobid in seen:
                continue
            seen.add(jobid)
            ids.append(jobid)
    return ids


def _build_detail_url_from_jobid(base_url: str, jobid: str) -> str:
    parsed = urlparse(str(base_url or ""))
    base_params = []
    has_page = False
    has_jobid = False
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        key_l = key.lower()
        if key_l == "page":
            base_params.append((key, "jobdetails"))
            has_page = True
            continue
        if key_l == "jobid":
            base_params.append((key, jobid))
            has_jobid = True
            continue
        base_params.append((key, value))

    if not has_page:
        base_params.append(("page", "jobdetails"))
    if not has_jobid:
        base_params.append(("Jobid", jobid))

    return urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, "", urlencode(base_params), "")
    )


def _max_pages(source: SourceRow) -> int:
    config = _config(source)
    return max(1, _safe_int(config.get("max_pages"), DEFAULT_MAX_PAGES))


def _max_detail_fetch(source: SourceRow) -> int:
    config = _config(source)
    return max(1, _safe_int(config.get("max_detail_fetch"), DEFAULT_MAX_DETAIL_FETCH))


def _headers(source: SourceRow) -> dict[str, str]:
    config = _config(source)
    user_agent = str(config.get("user_agent") or "").strip() or DEFAULT_USER_AGENT
    return {"User-Agent": user_agent, "Accept": "text/html,application/xhtml+xml"}


def _config(source: SourceRow) -> dict[str, Any]:
    raw = str(source.config_json or "{}").strip() or "{}"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clean_text(value: str) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split())


def _raise_if_bot_challenge(html: str, url: str, source_url: str) -> None:
    final = urlparse(str(url or ""))
    source = urlparse(str(source_url or ""))
    final_host = (final.hostname or "").lower()
    source_host = (source.hostname or "").lower()
    final_path = (final.path or "").lower()

    if "validate.perfdrive.com" in final_host:
        raise ValueError(
            "Blocked by Radware Bot Manager (validate.perfdrive.com redirect). "
            f"Requested {source_url} but received {url}. "
            "Ingestion cannot continue from this network/IP without allowlisting."
        )

    if (source_host.endswith(".njoyn.com") or source_host == "clients.njoyn.com") and (
        (not final_host.endswith(".njoyn.com")) or "/xweb/xweb.asp" not in final_path
    ):
        raise ValueError(
            "NJOYN source resolved to unexpected destination content. "
            f"Requested {source_url} but received {url}. "
            "Expected an xweb.asp listing page."
        )

    text = str(html or "").lower()
    markers = (
        "radware captcha page",
        "captcha.perfdrive.com",
        "please solve this captcha",
        "hcaptcha",
        "incident id:",
    )
    if any(marker in text for marker in markers):
        raise ValueError(
            "NJOYN source is returning a bot-protection CAPTCHA page "
            f"({url}). Ingestion cannot continue from this network/IP."
        )

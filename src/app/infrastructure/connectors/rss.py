from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from app.domain.job_posting import JobPosting
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow

DEFAULT_MAX_PAGES = 20
DEFAULT_MAX_DETAIL_FETCH = 200
DEFAULT_RSS_MIN_ITEMS = 25
DEFAULT_USER_AGENT = "LocalJobAggregator/rss-html-fallback"


def fetch(source: SourceRow) -> Any:
    return feedparser.parse(source.base_url)


def parse(raw: Any, source: SourceRow) -> list[JobPosting]:
    entries = list(getattr(raw, "entries", []) or [])
    jobs: list[JobPosting] = []

    for entry in entries:
        title = str(entry.get("title") or "").strip()
        apply_url = str(entry.get("link") or source.base_url).strip()
        if not title or not apply_url:
            continue

        summary = str(entry.get("summary") or entry.get("description") or "").strip()
        organization = str(entry.get("author") or source.name).strip() or source.name
        location = str(entry.get("location") or "Unknown").strip() or "Unknown"
        lower_text = f"{title} {summary}".lower()

        jobs.append(
            JobPosting(
                external_id=_external_id(entry, apply_url),
                title=title,
                organization=organization,
                location=location,
                is_remote="remote" in lower_text,
                is_hybrid="hybrid" in lower_text,
                posting_date=_posting_date(entry),
                apply_url=apply_url,
                description_text=summary or title,
            )
        )

    jobs = _augment_with_human_listing_if_needed(jobs=jobs, source=source)
    return jobs


def _external_id(entry: dict[str, Any], fallback: str) -> str:
    candidate = (
        entry.get("id")
        or entry.get("guid")
        or entry.get("link")
        or fallback
    )
    return str(candidate).strip()


def _posting_date(entry: dict[str, Any]) -> Optional[str]:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        dt = datetime(
            parsed.tm_year,
            parsed.tm_mon,
            parsed.tm_mday,
            parsed.tm_hour,
            parsed.tm_min,
            parsed.tm_sec,
            tzinfo=timezone.utc,
        )
        return dt.date().isoformat()

    text = str(entry.get("published") or entry.get("updated") or "").strip()
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        return text[:10]
    return None


def _augment_with_human_listing_if_needed(jobs: list[JobPosting], source: SourceRow) -> list[JobPosting]:
    config = _config(source)
    human_url = str(config.get("human_url") or "").strip()
    if not human_url:
        return jobs

    fallback_enabled = bool(config.get("html_fallback", True))
    min_items = max(1, _safe_int(config.get("rss_min_items"), DEFAULT_RSS_MIN_ITEMS))
    if (not fallback_enabled) or len(jobs) >= min_items:
        return jobs

    try:
        html_jobs = _parse_human_listing_jobs(source=source, human_url=human_url, config=config)
    except requests.RequestException:
        return jobs

    existing_keys = {
        _job_key(job.external_id, job.apply_url)
        for job in jobs
    }
    for job in html_jobs:
        key = _job_key(job.external_id, job.apply_url)
        if key in existing_keys:
            continue
        jobs.append(job)
        existing_keys.add(key)
    return jobs


def _parse_human_listing_jobs(source: SourceRow, human_url: str, config: dict[str, Any]) -> list[JobPosting]:
    max_pages = max(1, _safe_int(config.get("max_pages"), DEFAULT_MAX_PAGES))
    max_detail_fetch = max(1, _safe_int(config.get("max_detail_fetch"), DEFAULT_MAX_DETAIL_FETCH))
    headers = _headers(config)

    queue: list[str] = [human_url]
    seen_pages: set[str] = set()
    stubs: list[tuple[str, str, str, Optional[str]]] = []
    seen_detail_urls: set[str] = set()

    while queue and len(seen_pages) < max_pages:
        page_url = queue.pop(0)
        if page_url in seen_pages:
            continue
        seen_pages.add(page_url)

        response = requests.get(page_url, headers=headers, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(str(response.text or ""), "html.parser")
        final_url = str(response.url or page_url)

        for title, detail_url, location, posting_date in _extract_listing_stubs(soup, final_url):
            if detail_url in seen_detail_urls:
                continue
            seen_detail_urls.add(detail_url)
            stubs.append((title, detail_url, location, posting_date))

        for page in _extract_pagination_links(soup, final_url):
            if page not in seen_pages and page not in queue:
                queue.append(page)

    jobs: list[JobPosting] = []
    for title, detail_url, location, posting_date in stubs[:max_detail_fetch]:
        detail_html = ""
        try:
            detail_resp = requests.get(detail_url, headers=headers, timeout=30)
            detail_resp.raise_for_status()
            detail_html = str(detail_resp.text or "")
        except requests.RequestException:
            detail_html = ""

        description = _extract_detail_description(detail_html) or title
        combined_text = f"{title} {location} {description}".lower()
        jobs.append(
            JobPosting(
                external_id=_external_id_from_url(detail_url),
                title=title,
                organization=source.name,
                location=location or "Unknown",
                is_remote="remote" in combined_text,
                is_hybrid="hybrid" in combined_text,
                posting_date=posting_date,
                apply_url=detail_url,
                description_text=description,
            )
        )
    return jobs


def _extract_listing_stubs(
    soup: BeautifulSoup,
    base_url: str,
) -> list[tuple[str, str, str, Optional[str]]]:
    stubs: list[tuple[str, str, str, Optional[str]]] = []

    # Site-pattern path: table rows with title/date/location classes (e.g., Deloitte).
    for row in soup.select("tr.data-row"):
        links = row.select("a.jobTitle-link, a[href*='/job/'], a[href*='jobdetail']")
        if not links:
            continue
        link = links[0]
        detail_url = urljoin(base_url, str(link.get("href") or "").strip())
        title = _clean_text(link.get_text(" ", strip=True))
        if not title or not _looks_like_job_url(detail_url):
            continue
        location = _clean_text((row.select_one(".jobLocation") or row).get_text(" ", strip=True))
        posting_raw = _clean_text((row.select_one(".jobDate") or row).get_text(" ", strip=True))
        posting_date = _normalize_date(posting_raw)
        stubs.append((title, detail_url, location, posting_date))

    if stubs:
        return stubs

    # Generic fallback for other RSS-detected career pages.
    for link in soup.select("a.jobTitle-link, a[href*='/job/'], a[href*='jobdetail'], a[data-automation-id='jobTitle']"):
        href = str(link.get("href") or "").strip()
        title = _clean_text(link.get_text(" ", strip=True))
        if not href or not title:
            continue
        detail_url = urljoin(base_url, href)
        if not _looks_like_job_url(detail_url):
            continue
        stubs.append((title, detail_url, "Unknown", None))
    return stubs


def _extract_pagination_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    pages: list[str] = []
    seen: set[str] = set()
    for link in soup.select("a[href]"):
        href = str(link.get("href") or "").strip()
        if not href:
            continue
        text = _clean_text(link.get_text(" ", strip=True)).lower()
        if not text:
            continue
        abs_url = urljoin(base_url, href)
        abs_url_l = abs_url.lower()
        if (
            "page" in text
            or text.isdigit()
            or "next" in text
            or "/go/" in abs_url_l
            or "sortcolumn=" in abs_url_l
        ):
            if abs_url not in seen:
                seen.add(abs_url)
                pages.append(abs_url)
    return pages


def _extract_detail_description(html_doc: str) -> str:
    text = str(html_doc or "").strip()
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    for selector in (
        ".job-description",
        ".jobDescription",
        ".joqReqDescription",
        "#job-description",
        "#jobDescriptionText",
        "[data-automation-id='jobDescription']",
        "article",
        "main",
    ):
        node = soup.select_one(selector)
        if node:
            value = _clean_text(node.get_text(" ", strip=True))
            if len(value) > 60:
                return value[:8000]
    return _clean_text(soup.get_text(" ", strip=True))[:4000]


def _normalize_date(raw: str) -> Optional[str]:
    text = _clean_text(raw)
    if not text:
        return None
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        return text[:10]
    return None


def _external_id_from_url(url: str) -> str:
    path = urlparse(str(url or "")).path
    m = re.search(r"/(\d{6,})/?$", path)
    if m:
        return m.group(1)
    return str(url or "").strip()


def _looks_like_job_url(url: str) -> bool:
    value = str(url or "").lower()
    return (
        "/job/" in value
        or "jobdetail" in value
        or "/jobs/" in value
    )


def _job_key(external_id: Optional[str], apply_url: str) -> str:
    return (str(external_id or "").strip().lower() or str(apply_url or "").strip().lower())


def _headers(config: dict[str, Any]) -> dict[str, str]:
    user_agent = str(config.get("user_agent") or "").strip() or DEFAULT_USER_AGENT
    return {"User-Agent": user_agent}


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


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split())

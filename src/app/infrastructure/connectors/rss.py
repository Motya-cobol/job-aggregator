from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import feedparser

from app.domain.job_posting import JobPosting
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow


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

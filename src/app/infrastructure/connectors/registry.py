from __future__ import annotations

from typing import Any

from app.domain.job_posting import JobPosting
from app.infrastructure.connectors import njoyn_xweb
from app.infrastructure.connectors import rss
from app.infrastructure.connectors import smartrecruiters
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow


def fetch(source: SourceRow) -> Any:
    kind = source.kind.upper().strip()
    if kind == "RSS":
        return rss.fetch(source)
    if kind == "SMARTRECRUITERS":
        return smartrecruiters.fetch(source)
    if kind == "NJOYN_XWEB":
        return njoyn_xweb.fetch(source)
    raise ValueError(f"Unsupported source kind for fetch: {source.kind}")


def parse(raw: Any, source: SourceRow) -> list[JobPosting]:
    kind = source.kind.upper().strip()
    if kind == "RSS":
        return rss.parse(raw, source)
    if kind == "SMARTRECRUITERS":
        return smartrecruiters.parse(raw, source)
    if kind == "NJOYN_XWEB":
        return njoyn_xweb.parse(raw, source)
    raise ValueError(f"Unsupported source kind for parse: {source.kind}")

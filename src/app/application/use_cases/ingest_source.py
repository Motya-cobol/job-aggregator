from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from app.domain.job_posting import compute_job_hash
from app.infrastructure.connectors.registry import fetch, parse
from app.infrastructure.db.sqlite.repositories.jobs_repo import (
    finish_ingestion_run,
    mark_source_ingestion_error,
    mark_source_ingestion_success,
    start_ingestion_run,
    upsert_job,
)
from app.infrastructure.db.sqlite.repositories.sources_repo import get_source


@dataclass(frozen=True)
class IngestionResult:
    run_id: int
    source_id: int
    fetched_count: int
    parsed_count: int
    upserted_count: int
    error: str | None


def ingest_source_now(conn: sqlite3.Connection, source_id: int) -> IngestionResult:
    source = get_source(conn, source_id)
    if source is None:
        raise ValueError(f"Source id={source_id} not found")

    run_id = start_ingestion_run(conn, source_id)
    fetched_count = 0
    parsed_count = 0
    upserted_count = 0
    error: str | None = None

    try:
        raw = fetch(source)
        fetched_count = _raw_item_count(raw)
        jobs = parse(raw, source)
        parsed_count = len(jobs)

        for job in jobs:
            job_hash = compute_job_hash(source_id=source.id, job=job)
            upsert_job(conn, source_id=source.id, job_hash=job_hash, job=job)
            upserted_count += 1

        mark_source_ingestion_success(conn, source.id)
    except Exception as exc:
        error = str(exc)
        mark_source_ingestion_error(conn, source.id, error)
    finally:
        finish_ingestion_run(
            conn=conn,
            run_id=run_id,
            fetched_count=fetched_count,
            parsed_count=parsed_count,
            upserted_count=upserted_count,
            error=error,
        )

    return IngestionResult(
        run_id=run_id,
        source_id=source_id,
        fetched_count=fetched_count,
        parsed_count=parsed_count,
        upserted_count=upserted_count,
        error=error,
    )


def _raw_item_count(raw: Any) -> int:
    if isinstance(raw, list):
        return len(raw)
    entries = getattr(raw, "entries", None)
    if entries is None:
        return 0
    try:
        return len(entries)
    except Exception:
        return 0

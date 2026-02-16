from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.domain.job_posting import JobPosting


@dataclass
class JobListRow:
    id: int
    source_id: int
    source_name: str
    title: str
    organization: str
    location: str
    status: str
    posting_date: Optional[str]
    last_seen_at: str
    apply_url: str


@dataclass
class JobDetailRow:
    id: int
    source_id: int
    source_name: str
    external_id: Optional[str]
    title: str
    organization: str
    location: str
    is_remote: int
    is_hybrid: int
    posting_date: Optional[str]
    first_seen_at: str
    last_seen_at: str
    apply_url: str
    description_text: str
    status: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start_ingestion_run(conn: sqlite3.Connection, source_id: int) -> int:
    cur = conn.execute(
        """
        INSERT INTO ingestion_runs (source_id, started_at, finished_at, fetched_count, parsed_count, upserted_count, error)
        VALUES (?, ?, NULL, 0, 0, 0, NULL);
        """,
        (source_id, _now_iso()),
    )
    conn.commit()
    return int(cur.lastrowid)


def finish_ingestion_run(
    conn: sqlite3.Connection,
    run_id: int,
    fetched_count: int,
    parsed_count: int,
    upserted_count: int,
    error: Optional[str],
) -> None:
    conn.execute(
        """
        UPDATE ingestion_runs
        SET finished_at = ?, fetched_count = ?, parsed_count = ?, upserted_count = ?, error = ?
        WHERE id = ?;
        """,
        (_now_iso(), fetched_count, parsed_count, upserted_count, error, run_id),
    )
    conn.commit()


def mark_source_ingestion_success(conn: sqlite3.Connection, source_id: int) -> None:
    now = _now_iso()
    conn.execute(
        """
        UPDATE sources
        SET last_success_at = ?, last_error = NULL, updated_at = ?
        WHERE id = ?;
        """,
        (now, now, source_id),
    )
    conn.commit()


def mark_source_ingestion_error(conn: sqlite3.Connection, source_id: int, error: str) -> None:
    conn.execute(
        """
        UPDATE sources
        SET last_error = ?, updated_at = ?
        WHERE id = ?;
        """,
        (error[:1000], _now_iso(), source_id),
    )
    conn.commit()


def upsert_job(
    conn: sqlite3.Connection,
    source_id: int,
    job_hash: str,
    job: JobPosting,
) -> None:
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO jobs (
          job_hash, source_id, external_id, title, organization, location, is_remote, is_hybrid,
          posting_date, first_seen_at, last_seen_at, apply_url, description_text,
          keyword_score, keyword_matches_json, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '[]', 'NEW')
        ON CONFLICT(job_hash) DO UPDATE SET
          external_id = excluded.external_id,
          title = excluded.title,
          organization = excluded.organization,
          location = excluded.location,
          is_remote = excluded.is_remote,
          is_hybrid = excluded.is_hybrid,
          posting_date = COALESCE(excluded.posting_date, jobs.posting_date),
          last_seen_at = excluded.last_seen_at,
          apply_url = excluded.apply_url,
          description_text = excluded.description_text;
        """,
        (
            job_hash,
            source_id,
            job.external_id,
            job.title,
            job.organization,
            job.location,
            1 if job.is_remote else 0,
            1 if job.is_hybrid else 0,
            job.posting_date,
            now,
            now,
            job.apply_url,
            job.description_text,
        ),
    )


def list_jobs(
    conn: sqlite3.Connection,
    q: Optional[str] = None,
    source_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 200,
) -> list[JobListRow]:
    params: list[object] = []
    joins: list[str] = []
    where: list[str] = []

    q_term = (q or "").strip()
    if q_term:
        joins.append("JOIN jobs_fts ON jobs_fts.rowid = j.id")
        where.append("jobs_fts MATCH ?")
        params.append(q_term)

    if source_id is not None:
        where.append("j.source_id = ?")
        params.append(source_id)

    status_term = (status or "").strip()
    if status_term:
        where.append("j.status = ?")
        params.append(status_term)

    query = """
        SELECT
          j.id, j.source_id, s.name AS source_name, j.title, j.organization, j.location,
          j.status, j.posting_date, j.last_seen_at, j.apply_url
        FROM jobs j
        JOIN sources s ON s.id = j.source_id
    """
    if joins:
        query += "\n" + "\n".join(joins)
    if where:
        query += "\nWHERE " + " AND ".join(where)
    query += "\nORDER BY j.last_seen_at DESC, j.id DESC LIMIT ?;"
    params.append(limit)

    rows = conn.execute(query, tuple(params)).fetchall()
    return [JobListRow(**dict(row)) for row in rows]


def get_job(conn: sqlite3.Connection, job_id: int) -> Optional[JobDetailRow]:
    row = conn.execute(
        """
        SELECT
          j.id, j.source_id, s.name AS source_name, j.external_id, j.title, j.organization, j.location,
          j.is_remote, j.is_hybrid, j.posting_date, j.first_seen_at, j.last_seen_at,
          j.apply_url, j.description_text, j.status
        FROM jobs j
        JOIN sources s ON s.id = j.source_id
        WHERE j.id = ?;
        """,
        (job_id,),
    ).fetchone()
    return JobDetailRow(**dict(row)) if row else None


def list_job_statuses(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT status FROM jobs WHERE status IS NOT NULL AND status != '' ORDER BY status ASC;"
    ).fetchall()
    return [str(row["status"]) for row in rows]

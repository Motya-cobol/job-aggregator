from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional


@dataclass
class SourceRow:
    id: int
    name: str
    kind: str
    base_url: str
    config_json: str
    enabled: int
    scan_interval_minutes: int
    last_success_at: Optional[str]
    last_error: Optional[str]
    created_at: str
    updated_at: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def list_sources(conn: sqlite3.Connection) -> List[SourceRow]:
    rows = conn.execute(
        """
        SELECT id, name, kind, base_url, config_json, enabled, scan_interval_minutes,
               last_success_at, last_error, created_at, updated_at
        FROM sources
        ORDER BY enabled DESC, name ASC;
        """
    ).fetchall()
    return [SourceRow(**dict(r)) for r in rows]


def get_source(conn: sqlite3.Connection, source_id: int) -> Optional[SourceRow]:
    row = conn.execute(
        """
        SELECT id, name, kind, base_url, config_json, enabled, scan_interval_minutes,
               last_success_at, last_error, created_at, updated_at
        FROM sources
        WHERE id = ?;
        """,
        (source_id,),
    ).fetchone()
    return SourceRow(**dict(row)) if row else None


def upsert_source(
    conn: sqlite3.Connection,
    source_id: Optional[int],
    name: str,
    kind: str,
    base_url: str,
    enabled: int,
    scan_interval_minutes: int,
    config_json: str,
) -> int:
    now = _now_iso()
    if source_id is None:
        cur = conn.execute(
            """
            INSERT INTO sources (name, kind, base_url, config_json, enabled, scan_interval_minutes,
                                 last_success_at, last_error, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?);
            """,
            (name, kind, base_url, config_json, enabled, scan_interval_minutes, now, now),
        )
        conn.commit()
        return int(cur.lastrowid)

    conn.execute(
        """
        UPDATE sources
        SET name = ?, kind = ?, base_url = ?, config_json = ?, enabled = ?, scan_interval_minutes = ?,
            updated_at = ?
        WHERE id = ?;
        """,
        (name, kind, base_url, config_json, enabled, scan_interval_minutes, now, source_id),
    )
    conn.commit()
    return source_id


def toggle_source(conn: sqlite3.Connection, source_id: int) -> None:
    now = _now_iso()
    conn.execute(
        """
        UPDATE sources
        SET enabled = CASE WHEN enabled = 1 THEN 0 ELSE 1 END,
            updated_at = ?
        WHERE id = ?;
        """,
        (now, source_id),
    )
    conn.commit()


def delete_source(conn: sqlite3.Connection, source_id: int) -> bool:
    """
    Delete source and all dependent records that reference it.
    Returns True when a source row was deleted, False otherwise.
    """
    cur = conn.cursor()
    cur.execute("BEGIN;")
    try:
        cur.execute(
            "DELETE FROM pipeline WHERE job_id IN (SELECT id FROM jobs WHERE source_id = ?);",
            (source_id,),
        )
        cur.execute(
            "DELETE FROM job_tags WHERE job_id IN (SELECT id FROM jobs WHERE source_id = ?);",
            (source_id,),
        )
        cur.execute("DELETE FROM jobs WHERE source_id = ?;", (source_id,))
        cur.execute("DELETE FROM ingestion_runs WHERE source_id = ?;", (source_id,))
        cur.execute("DELETE FROM sources WHERE id = ?;", (source_id,))
        deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise

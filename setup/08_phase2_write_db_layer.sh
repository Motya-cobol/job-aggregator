#!/usr/bin/env bash
# setup/08_phase2_write_db_layer.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d setup ] || [ ! -d src/app ]; then
  echo "ERROR: Run this from the repo root (folder containing ./setup and ./src)." >&2
  exit 1
fi

echo "Phase 2/1: Writing DB layer files..."

mkdir -p src/app/infrastructure/db/sqlite/repositories
mkdir -p src/app/scripts

cat > src/app/settings.py <<'EOF'
from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    db_path: str = "./data/jobs.sqlite3"
    user_agent: str = "LocalJobAggregator/0.1 (+local)"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def db_path_abs(self) -> Path:
        return Path(self.db_path).expanduser().resolve()
EOF

cat > src/app/infrastructure/db/sqlite/connection.py <<'EOF'
from __future__ import annotations

import sqlite3
from pathlib import Path


def connect(db_path: str) -> sqlite3.Connection:
    path = Path(db_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")

    return conn
EOF

cat > src/app/infrastructure/db/sqlite/schema.py <<'EOF'
from __future__ import annotations

import sqlite3
from typing import Dict, List


DDL_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS sources (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      kind TEXT NOT NULL,
      base_url TEXT NOT NULL,
      config_json TEXT NOT NULL DEFAULT '{}',
      enabled INTEGER NOT NULL DEFAULT 1,
      scan_interval_minutes INTEGER NOT NULL DEFAULT 360,
      last_success_at TEXT NULL,
      last_error TEXT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_sources_enabled ON sources(enabled);",
    """
    CREATE TABLE IF NOT EXISTS ingestion_runs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      source_id INTEGER NOT NULL REFERENCES sources(id),
      started_at TEXT NOT NULL,
      finished_at TEXT NULL,
      fetched_count INTEGER NOT NULL DEFAULT 0,
      parsed_count INTEGER NOT NULL DEFAULT 0,
      upserted_count INTEGER NOT NULL DEFAULT 0,
      error TEXT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_runs_source ON ingestion_runs(source_id);",
    """
    CREATE TABLE IF NOT EXISTS jobs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      job_hash TEXT NOT NULL UNIQUE,
      source_id INTEGER NOT NULL REFERENCES sources(id),
      external_id TEXT NULL,
      title TEXT NOT NULL,
      organization TEXT NOT NULL,
      location TEXT NOT NULL,
      is_remote INTEGER NOT NULL DEFAULT 0,
      is_hybrid INTEGER NOT NULL DEFAULT 0,
      posting_date TEXT NULL,
      first_seen_at TEXT NOT NULL,
      last_seen_at TEXT NOT NULL,
      apply_url TEXT NOT NULL,
      description_text TEXT NOT NULL,
      keyword_score INTEGER NOT NULL DEFAULT 0,
      keyword_matches_json TEXT NOT NULL DEFAULT '[]',
      status TEXT NOT NULL DEFAULT 'NEW'
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source_id);",
    "CREATE INDEX IF NOT EXISTS idx_jobs_org ON jobs(organization);",
    "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);",
    "CREATE INDEX IF NOT EXISTS idx_jobs_last_seen ON jobs(last_seen_at);",
    """
    CREATE TABLE IF NOT EXISTS tags (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL UNIQUE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS job_tags (
      job_id INTEGER NOT NULL REFERENCES jobs(id),
      tag_id INTEGER NOT NULL REFERENCES tags(id),
      PRIMARY KEY (job_id, tag_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS rulesets (
      id INTEGER PRIMARY KEY CHECK (id = 1),
      ruleset_json TEXT NOT NULL
    );
    """,
    "INSERT OR IGNORE INTO rulesets (id, ruleset_json) VALUES (1, '{}');",
    """
    CREATE TABLE IF NOT EXISTS pipeline (
      job_id INTEGER PRIMARY KEY REFERENCES jobs(id),
      stage TEXT NOT NULL DEFAULT 'NONE',
      notes TEXT NOT NULL DEFAULT '',
      updated_at TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_pipeline_stage ON pipeline(stage);",
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(
      title, organization, location, description_text,
      content='jobs',
      content_rowid='id'
    );
    """,
    """
    CREATE TRIGGER IF NOT EXISTS jobs_ai AFTER INSERT ON jobs BEGIN
      INSERT INTO jobs_fts(rowid, title, organization, location, description_text)
      VALUES (new.id, new.title, new.organization, new.location, new.description_text);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS jobs_ad AFTER DELETE ON jobs BEGIN
      INSERT INTO jobs_fts(jobs_fts, rowid, title, organization, location, description_text)
      VALUES('delete', old.id, old.title, old.organization, old.location, old.description_text);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS jobs_au AFTER UPDATE ON jobs BEGIN
      INSERT INTO jobs_fts(jobs_fts, rowid, title, organization, location, description_text)
      VALUES('delete', old.id, old.title, old.organization, old.location, old.description_text);
      INSERT INTO jobs_fts(rowid, title, organization, location, description_text)
      VALUES (new.id, new.title, new.organization, new.location, new.description_text);
    END;
    """,
]


def init_db(conn: sqlite3.Connection) -> None:
    try:
        cur = conn.cursor()
        for stmt in DDL_STATEMENTS:
            cur.execute(stmt)
        conn.commit()
    except sqlite3.OperationalError as e:
        msg = str(e).lower()
        if "fts5" in msg or "no such module" in msg:
            raise RuntimeError(
                "SQLite FTS5 is not available in your SQLite build. "
                "You need a SQLite build with FTS5 enabled."
            ) from e
        raise


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name = ? LIMIT 1;",
        (name,),
    ).fetchone()
    return row is not None


def fts_exists(conn: sqlite3.Connection) -> bool:
    return table_exists(conn, "jobs_fts")


def schema_health(conn: sqlite3.Connection) -> Dict[str, bool]:
    required_tables = [
        "sources",
        "ingestion_runs",
        "jobs",
        "tags",
        "job_tags",
        "rulesets",
        "pipeline",
    ]
    ok_tables = all(table_exists(conn, t) for t in required_tables)
    ok_fts = fts_exists(conn)
    return {"tables_ok": ok_tables, "fts_ok": ok_fts}
EOF

cat > src/app/infrastructure/db/sqlite/repositories/sources_repo.py <<'EOF'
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
EOF

cat > src/app/scripts/init_db.py <<'EOF'
from __future__ import annotations

from app.settings import Settings
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.schema import init_db, schema_health


def main() -> None:
    settings = Settings()
    conn = connect(settings.db_path)
    init_db(conn)
    health = schema_health(conn)
    conn.close()

    print("DB initialized OK")
    print(f"DB_PATH={settings.db_path}")
    print(f"tables_ok={health['tables_ok']}")
    print(f"fts_ok={health['fts_ok']}")


if __name__ == "__main__":
    main()
EOF

echo "Phase 2/1 complete."

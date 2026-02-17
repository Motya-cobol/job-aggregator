#!/usr/bin/env bash
# setup/smoke_njoyn.sh
# Optional network smoke for NJOYN_XWEB discovery + ingestion + FTS.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run ./run_setup_all.sh first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="$(pwd)/src"

python - <<'PY'
import os
import re
import tempfile

from app.application.use_cases.ingest_source import ingest_source_now
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.repositories.jobs_repo import list_jobs
from app.infrastructure.db.sqlite.repositories.sources_repo import upsert_source
from app.infrastructure.db.sqlite.schema import init_db
from app.infrastructure.discovery.source_discovery import discover_source_from_url

EXAMPLE_URL = "https://clients.njoyn.com/cl3/xweb/xweb.asp?CLID=53103&page=joblisting&lang=1"

result = discover_source_from_url(EXAMPLE_URL)
if not result.ok:
    raise SystemExit(f"Discovery failed: {result.error}")
if result.kind != "NJOYN_XWEB":
    raise SystemExit(f"Expected NJOYN_XWEB, got: {result.kind}")
if "page=joblisting" not in str(result.base_url or "").lower():
    raise SystemExit(f"Unexpected normalized base_url: {result.base_url}")
if "human_url" not in str(result.config_json or ""):
    raise SystemExit(f"config_json missing human_url: {result.config_json}")

fd, db_path = tempfile.mkstemp(prefix="job-agg-njoyn-", suffix=".sqlite3")
os.close(fd)

conn = connect(db_path)
try:
    init_db(conn)
    source_id = upsert_source(
        conn=conn,
        source_id=None,
        name="Njoyn Smoke",
        kind="NJOYN_XWEB",
        base_url=str(result.base_url or EXAMPLE_URL),
        enabled=1,
        scan_interval_minutes=360,
        config_json=str(result.config_json or "{}"),
    )
    ingest = ingest_source_now(conn, source_id=source_id)
    if ingest.error:
        raise SystemExit(f"Ingestion failed: {ingest.error}")
    if ingest.upserted_count < 1:
        raise SystemExit(
            f"Expected at least 1 upserted job, got {ingest.upserted_count} "
            f"(fetched={ingest.fetched_count}, parsed={ingest.parsed_count})"
        )

    rows = list_jobs(conn, source_id=source_id, limit=1)
    if not rows:
        raise SystemExit("No rows found after ingestion.")
    first_title = rows[0].title
    tokens = re.findall(r"[A-Za-z]{4,}", first_title)
    keyword = (tokens[0].lower() if tokens else "job") + "*"
    hits = list_jobs(conn, q=keyword, source_id=source_id, limit=20)
    if not hits:
        raise SystemExit(f"FTS query produced no results for keyword: {keyword}")

    print(
        "NJOYN smoke OK:",
        f"source_id={source_id}",
        f"fetched={ingest.fetched_count}",
        f"parsed={ingest.parsed_count}",
        f"upserted={ingest.upserted_count}",
        f"fts_keyword={keyword}",
        f"fts_hits={len(hits)}",
    )
finally:
    conn.close()
    try:
        os.remove(db_path)
    except OSError:
        pass
PY

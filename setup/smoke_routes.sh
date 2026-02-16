#!/usr/bin/env bash
# setup/smoke_routes.sh
# Verify runtime imports and SQLite/FTS availability.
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

python -c "import sqlite3; print('sqlite3 OK:', sqlite3.sqlite_version)"
python - <<'PY'
import sqlite3, sys
try:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    print("FTS5 OK")
except Exception as e:
    print("FTS5 NOT OK:", e)
    sys.exit(1)
PY

python -c "from app.main import app; print('App OK:', app.title, app.version)"
echo "Smoke checks OK."

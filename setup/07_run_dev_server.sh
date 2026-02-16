#!/usr/bin/env bash
# setup/07_run_dev_server.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run installer first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "Starting server..."
echo "Open: http://127.0.0.1:8000"
exec uvicorn app.main:app --app-dir src --reload

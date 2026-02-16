#!/usr/bin/env bash
# setup/run_app_server.sh
# Run the FastAPI development server.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run ./run_setup_all.sh first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi

export PYTHONPATH="$(pwd)/src"
echo "Starting app server..."
echo "Open: http://127.0.0.1:8000"
exec uvicorn app.main:app --app-dir src --reload

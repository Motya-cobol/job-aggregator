#!/usr/bin/env bash
# setup/init_db.sh
# Initialize local SQLite database schema.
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

if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi

python src/app/scripts/init_db.py
echo "Database initialized."

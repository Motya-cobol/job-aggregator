#!/usr/bin/env bash
# setup/10_phase2_init_db.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -f ./setup_lib.sh ]; then
  echo "ERROR: ./setup_lib.sh not found in repo root." >&2
  exit 1
fi
# shellcheck disable=SC1091
source ./setup_lib.sh

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run setup/03_create_venv_and_install.sh first." >&2
  exit 1
fi

echo "Phase 2/3: Initializing SQLite DB + schema + FTS5..."

if [ ! -f .env ] && [ -f .env.example ]; then
  echo "No .env found. Copying .env.example -> .env"
  cp .env.example .env
fi

if is_debian_like; then
  if ! python_has_sqlite || ! python_has_fts5 || ! have_cmd sqlite3; then
    echo "SQLite prerequisites missing or incomplete."
    if confirm_install; then
      ensure_debian_sqlite_prereqs
    else
      die "SQLite prerequisites missing; re-run with AUTO_INSTALL_OS_DEPS=1 or install manually."
    fi
  fi
fi

if ! python_has_sqlite; then die "Python sqlite3 module is not available."; fi
if ! python_has_fts5; then die "SQLite FTS5 support is not available."; fi

# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="$(pwd)/src"

python src/app/scripts/init_db.py
echo "Phase 2/3 complete."

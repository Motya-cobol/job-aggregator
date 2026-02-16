#!/usr/bin/env bash
# setup/05_smoke_test.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run setup/03_create_venv_and_install.sh first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="$(pwd)/src"

python -c "import fastapi, jinja2, requests, feedparser, bs4; print('Imports OK')"
python -c "import app; import app.main; print('App module OK:', app.main.app.title, app.main.app.version)"

echo "Smoke test OK."

#!/usr/bin/env bash
set -euo pipefail

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run setup/03_create_venv_and_install.sh first."
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

# Ensure src/ is on the Python import path (so `import app` works)
export PYTHONPATH="$(pwd)/src"

python -c "import fastapi, jinja2; print('Imports OK:', fastapi.__version__)"
python -c "from app.main import app; print('App import OK:', app.title)"
echo "Smoke test OK."
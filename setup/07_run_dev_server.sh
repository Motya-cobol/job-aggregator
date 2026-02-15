#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
source .venv/bin/activate
uvicorn app.main:app --app-dir src --reload --host 127.0.0.1 --port 8000
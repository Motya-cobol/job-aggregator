#!/usr/bin/env bash
# setup/check_all.sh
# Unified local validation entrypoint.
#
# Optional network-dependent checks:
#   RUN_NETWORK_SMOKE=1 ./setup/check_all.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "ERROR: .venv not found. Run ./run_setup_all.sh first." >&2
  exit 1
fi

echo "==> smoke_test"
bash ./setup/smoke_test.sh

echo "==> smoke_routes"
bash ./setup/smoke_routes.sh

echo "==> unit tests (tests/test_njoyn_xweb.py)"
# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH="$(pwd)/src"
python ./tests/test_njoyn_xweb.py
python ./tests/test_rss_html_fallback.py

echo "==> compile check"
python -m compileall -q src tests

if [ "${RUN_NETWORK_SMOKE:-0}" = "1" ]; then
  echo "==> network smoke (NJOYN)"
  bash ./setup/smoke_njoyn.sh
else
  echo "==> skipping network smoke (set RUN_NETWORK_SMOKE=1 to enable)"
fi

echo "All checks passed."

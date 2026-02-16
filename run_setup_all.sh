#!/usr/bin/env bash
# run_setup_all.sh
# -----------------------------------------------------------------------------
# Dependency-only setup entrypoint from repo root.
#
# Non-interactive installs:
#   AUTO_INSTALL_OS_DEPS=1 ./run_setup_all.sh
# -----------------------------------------------------------------------------
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [ ! -d setup ]; then
  echo "ERROR: ./setup directory not found. Run from the repo root." >&2
  exit 1
fi

echo "Running setup scripts from: $ROOT_DIR"
echo

bash ./setup/check_prereqs.sh
bash ./setup/install_python_deps.sh
bash ./setup/smoke_test.sh

echo
echo "Dependency setup complete."
echo "Start servers with:"
echo "  ./run_servers_all.sh"

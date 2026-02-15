#!/usr/bin/env bash
# Run all setup scripts in the correct order from repo root.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [ ! -d setup ]; then
  echo "ERROR: ./setup directory not found. Run from the repo root." >&2
  exit 1
fi

# Make scripts executable
chmod +x setup/*.sh || true
chmod +x ./setup_lib.sh || true

echo "Running setup scripts from: $ROOT_DIR"
echo

./setup/00_check_prereqs.sh
./setup/01_init_repo_and_dirs.sh
./setup/02_write_base_files.sh
./setup/03_create_venv_and_install.sh
./setup/04_write_app_scaffold.sh
./setup/05_smoke_test.sh
./setup/06_first_commit.sh

echo
echo "Setup complete."
echo "To start the dev server:"
echo "  ./setup/07_run_dev_server.sh"

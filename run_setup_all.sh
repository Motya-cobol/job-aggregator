#!/usr/bin/env bash
# run_setup_all.sh
# -----------------------------------------------------------------------------
# Runs setup scripts in the correct order from repo root.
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

chmod +x setup/*.sh 2>/dev/null || true
chmod +x ./setup_lib.sh 2>/dev/null || true

echo "Running setup scripts from: $ROOT_DIR"
echo

./setup/00_check_prereqs.sh
./setup/01_init_repo_and_dirs.sh
./setup/02_write_base_files.sh
./setup/03_create_venv_and_install.sh
./setup/04_write_app_scaffold.sh
./setup/05_smoke_test.sh

# Phase 2
./setup/08_phase2_write_db_layer.sh
./setup/09_phase2_write_routes_templates.sh
./setup/10_phase2_init_db.sh
./setup/11_phase2_smoke_routes.sh

# Optional first commit
if [ -d .git ] && command -v git >/dev/null 2>&1; then
  if [ -n "$(git status --porcelain)" ]; then
    ./setup/06_first_commit.sh
  else
    echo "Skipping commit: no changes to commit."
  fi
else
  echo "Skipping commit: git repo not initialized or git not installed."
fi

echo
echo "Setup complete."
echo "Start the dev server:"
echo "  ./setup/07_run_dev_server.sh"

#!/usr/bin/env bash
# setup/03_create_venv_and_install.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -f ./setup_lib.sh ]; then
  echo "ERROR: setup_lib.sh not found in repo root." >&2
  exit 1
fi
# shellcheck disable=SC1091
source ./setup_lib.sh

if [ ! -f requirements.txt ]; then
  echo "ERROR: requirements.txt not found. Run setup/02_write_base_files.sh first." >&2
  exit 1
fi

echo "Creating venv (if needed)..."

if [ ! -d .venv ]; then
  set +e
  python3 -m venv .venv
  rc=$?
  set -e
  if [ "$rc" -ne 0 ]; then
    echo "Virtual environment creation failed."
    if is_debian_like; then
      echo "On Debian/Ubuntu/Mint you likely need python3-venv."
      if confirm_install; then
        ensure_debian_python_prereqs
        python3 -m venv .venv
      else
        echo "Install manually:"
        echo "  sudo apt-get update && sudo apt-get install -y python3-venv"
        exit 1
      fi
    else
      exit 1
    fi
  fi
fi

# shellcheck disable=SC1091
source .venv/bin/activate

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt

echo "Done: venv ready and dependencies installed."

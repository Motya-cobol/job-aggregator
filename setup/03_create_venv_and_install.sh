#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
source "$(dirname "$0")/../setup_lib.sh"

[ -f requirements.txt ] || die "requirements.txt not found. Run setup/02_write_base_files.sh first."

info "Preparing Python environment..."

if ! python_ok_version; then
  die "Python $(python_ver) is too old. Need Python 3.10+."
fi

# If venv bits missing, try to install them (Debian-like only)
if ! python_has_venv; then
  warn "Python venv/ensurepip not available. Attempting to install OS prereqs..."
  ensure_debian_python_prereqs
  python_has_venv || die "Still missing venv/ensurepip after install. Check your Python installation."
fi

# Create venv
if [ ! -d .venv ]; then
  info "Creating venv..."
  if ! python3 -m venv .venv; then
    warn "Venv creation failed. Attempting OS prereqs install and retry..."
    ensure_debian_python_prereqs
    python3 -m venv .venv
  fi
else
  info ".venv already exists (skipping creation)."
fi

info "Activating venv..."
# shellcheck disable=SC1091
source .venv/bin/activate

info "Upgrading pip..."
python -m pip install --upgrade pip wheel

info "Installing requirements..."
pip install -r requirements.txt

info "Done: venv ready."

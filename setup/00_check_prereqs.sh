#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
source "$(dirname "$0")/../setup_lib.sh"

info "Checking prerequisites..."

have_cmd git || die "git not found. Install it (e.g., sudo apt-get install -y git)."
have_cmd python3 || die "python3 not found. Install Python 3."

if ! python_ok_version; then
  die "Python $(python_ver) is too old. Need Python 3.10+."
fi

info "Python version OK: $(python3 -V)"

if python_has_venv; then
  info "venv/ensurepip OK"
else
  warn "python venv/ensurepip missing (venv creation will fail until installed)."
  if is_debian_like; then
    echo "On Debian/Ubuntu/Mint, fix with one of:"
    echo "  sudo apt-get install -y python3-venv"
    echo "  # or version-specific:"
    echo "  sudo apt-get install -y python$(python_ver)-venv"
  fi
fi

if python_has_pip; then
  info "pip OK"
else
  warn "pip missing."
  if is_debian_like; then
    echo "On Debian/Ubuntu/Mint, fix with:"
    echo "  sudo apt-get install -y python3-pip"
  fi
fi

info "OK: checks complete."

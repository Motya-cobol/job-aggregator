#!/usr/bin/env bash
# setup/00_check_prereqs.sh
# -----------------------------------------------------------------------------
# Clean-install gatekeeper. This runs BEFORE anything else.
#
# Checks:
# - python3 exists and is >= 3.10
# - python3 has venv + pip prerequisites (and can auto-install on Debian-like)
# - sqlite3 CLI (recommended)
# - Python sqlite3 module (required)
# - SQLite FTS5 support (required)
#
# Auto-install:
# - Interactive prompt OR set AUTO_INSTALL_OS_DEPS=1
# -----------------------------------------------------------------------------
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -f ./setup_lib.sh ]; then
  echo "ERROR: setup_lib.sh not found in repo root." >&2
  exit 1
fi
# shellcheck disable=SC1091
source ./setup_lib.sh

echo "Checking prerequisites..."

# python3
if ! have_cmd python3; then
  echo "python3 not found."
  if is_debian_like && confirm_install; then
    _apt_install python3
  else
    die "Install python3, then re-run. (Debian/Ubuntu: sudo apt-get install -y python3)"
  fi
fi

if ! python_ok_version; then
  echo "Detected python version: $(python_ver)"
  die "Python 3.10+ is required. On Ubuntu 22.04+ this is default."
fi

# venv + pip
if ! python_has_venv || ! python_has_pip; then
  echo "Python venv/pip prerequisites are missing."
  if is_debian_like && confirm_install; then
    ensure_debian_python_prereqs
  else
    echo "Install on Debian/Ubuntu/Mint:"
    echo "  sudo apt-get update"
    echo "  sudo apt-get install -y python3-venv python3-pip"
    die "Missing python venv/pip prerequisites."
  fi
fi

# sqlite + fts5
missing_sqlite=0
if ! python_has_sqlite; then
  echo "Python sqlite3 module is missing (import sqlite3 fails)."
  missing_sqlite=1
fi
if ! python_has_fts5; then
  echo "SQLite FTS5 support is missing."
  missing_sqlite=1
fi
if ! have_cmd sqlite3; then
  echo "sqlite3 CLI is missing (recommended)."
  missing_sqlite=1
fi

if [ "$missing_sqlite" -eq 1 ]; then
  if is_debian_like && confirm_install; then
    ensure_debian_sqlite_prereqs
  else
    echo
    echo "Install on Debian/Ubuntu/Mint:"
    echo "  sudo apt-get update"
    echo "  sudo apt-get install -y sqlite3 libsqlite3-0"
    echo
    echo "If Python sqlite3 module is missing:"
    echo "  sudo apt-get install -y python3"
    die "SQLite prerequisites missing."
  fi
fi

# re-check
if ! python_has_sqlite; then
  die "Python sqlite3 module still missing. Install a Python build with sqlite support."
fi
if ! python_has_fts5; then
  die "FTS5 still missing. You need SQLite built with FTS5 enabled."
fi

echo "OK: python3 $(python_ver)"
echo "OK: python venv/pip prerequisites present"
echo "OK: sqlite3 module present; FTS5 present"
if have_cmd sqlite3; then
  echo "OK: sqlite3 CLI present ($(command -v sqlite3))"
else
  warn "sqlite3 CLI not found (optional)."
fi
echo "Prerequisites check passed."

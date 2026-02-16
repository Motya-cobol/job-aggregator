#!/usr/bin/env bash
# setup_lib.sh
# -----------------------------------------------------------------------------
# Shared helpers for dependency setup scripts (Debian/Ubuntu/Linux Mint friendly).
#
# Environment flags:
#   AUTO_INSTALL_OS_DEPS=1    # install missing OS deps without prompting (Debian-like only)
# -----------------------------------------------------------------------------
set -euo pipefail

die()  { echo "ERROR: $*" >&2; exit 1; }
warn() { echo "WARNING: $*" >&2; }
info() { echo "INFO: $*"; }

have_cmd() { command -v "$1" >/dev/null 2>&1; }

is_tty() { [ -t 0 ] && [ -t 1 ]; }

should_auto_install() { [ "${AUTO_INSTALL_OS_DEPS:-0}" = "1" ]; }

confirm_install() {
  if should_auto_install; then
    return 0
  fi
  if ! is_tty; then
    return 1
  fi
  echo
  read -r -p "Install missing OS dependencies now? [y/N] " ans
  case "${ans:-}" in
    y|Y|yes|YES) return 0 ;;
    *) return 1 ;;
  esac
}

is_debian_like() {
  [ -f /etc/os-release ] || return 1
  . /etc/os-release
  case "${ID:-}" in
    debian|ubuntu|linuxmint|pop|elementary|kali) return 0 ;;
  esac
  case "${ID_LIKE:-}" in
    *debian*|*ubuntu*) return 0 ;;
  esac
  return 1
}

python_ver() {
  python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
}

python_ok_version() {
  python3 -c 'import sys; raise SystemExit(0 if (sys.version_info.major==3 and sys.version_info.minor>=10) else 1)'
}

python_has_venv() {
  python3 -c 'import venv, ensurepip' >/dev/null 2>&1
}

python_has_pip() {
  python3 -m pip --version >/dev/null 2>&1
}

python_has_sqlite() {
  python3 -c 'import sqlite3; print(sqlite3.sqlite_version)' >/dev/null 2>&1
}

python_has_fts5() {
  python3 - <<'PY' >/dev/null 2>&1
import sqlite3, sys
try:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    sys.exit(0)
except Exception:
    sys.exit(1)
PY
}

apt_pkg_exists() {
  have_cmd apt-cache || return 1
  apt-cache show "$1" >/dev/null 2>&1
}

_apt_install() {
  is_debian_like || die "Auto-install only implemented for Debian/Ubuntu/Mint."
  have_cmd apt-get || die "apt-get not found."
  if [ "$#" -eq 0 ]; then return 0; fi
  if ! have_cmd sudo; then
    echo "Missing sudo. Run manually as root:"
    echo "  apt-get update"
    echo "  apt-get install -y $*"
    exit 1
  fi
  info "Installing OS packages: $*"
  sudo apt-get update
  sudo apt-get install -y "$@"
}

ensure_debian_python_prereqs() {
  is_debian_like || die "Auto-install only implemented for Debian/Ubuntu/Mint."
  have_cmd apt-get || die "apt-get not found."

  local ver minor_venv generic_venv pkgs=()
  ver="$(python_ver)"
  minor_venv="python${ver}-venv"
  generic_venv="python3-venv"

  if ! python_has_venv; then
    if apt_pkg_exists "$minor_venv"; then pkgs+=("$minor_venv"); else pkgs+=("$generic_venv"); fi
  fi
  if ! python_has_pip; then pkgs+=("python3-pip"); fi

  if [ ${#pkgs[@]} -eq 0 ]; then
    info "Python venv/pip prereqs already present."
    return 0
  fi
  _apt_install "${pkgs[@]}"
}

ensure_debian_sqlite_prereqs() {
  is_debian_like || die "Auto-install only implemented for Debian/Ubuntu/Mint."
  have_cmd apt-get || die "apt-get not found."

  local pkgs=()

  if ! have_cmd sqlite3; then pkgs+=("sqlite3"); fi
  if apt_pkg_exists "libsqlite3-0"; then pkgs+=("libsqlite3-0"); fi
  if ! python_has_sqlite; then pkgs+=("python3"); fi

  if python_has_sqlite && ! python_has_fts5; then
    if apt_pkg_exists "libsqlite3-mod-fts5"; then pkgs+=("libsqlite3-mod-fts5"); fi
  fi

  if [ ${#pkgs[@]} -gt 0 ]; then
    local uniq=()
    local p
    for p in "${pkgs[@]}"; do
      if [[ ! " ${uniq[*]} " =~ " ${p} " ]]; then uniq+=("$p"); fi
    done
    _apt_install "${uniq[@]}"
  else
    info "SQLite prereqs already present."
  fi
}

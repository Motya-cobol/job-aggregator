#!/usr/bin/env bash
# Shared helpers for setup scripts (Debian/Ubuntu/Linux Mint friendly).
set -euo pipefail

die() { echo "ERROR: $*" >&2; exit 1; }
warn() { echo "WARNING: $*" >&2; }
info() { echo "INFO: $*"; }

have_cmd() { command -v "$1" >/dev/null 2>&1; }

is_debian_like() {
  [ -f /etc/os-release ] || return 1
  # shellcheck disable=SC1091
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

apt_pkg_exists() {
  # usage: apt_pkg_exists package_name
  have_cmd apt-cache || return 1
  apt-cache show "$1" >/dev/null 2>&1
}

ensure_debian_python_prereqs() {
  # Installs venv/pip bits if missing (Debian/Ubuntu/Mint only).
  is_debian_like || die "Auto-install only implemented for Debian/Ubuntu/Mint. Install venv/pip packages manually for your distro."
  have_cmd apt-get || die "apt-get not found."
  have_cmd dpkg || die "dpkg not found."

  local ver minor_venv generic_venv pkgs=()
  ver="$(python_ver)"
  minor_venv="python${ver}-venv"
  generic_venv="python3-venv"

  # venv/ensurepip missing -> install venv package
  if ! python_has_venv; then
    if apt_pkg_exists "$minor_venv"; then
      pkgs+=("$minor_venv")
    else
      pkgs+=("$generic_venv")
    fi
  fi

  # pip missing -> install python3-pip
  if ! python_has_pip; then
    pkgs+=("python3-pip")
  fi

  if [ ${#pkgs[@]} -eq 0 ]; then
    info "Python venv/pip prereqs already present."
    return 0
  fi

  if ! have_cmd sudo; then
    echo "Missing sudo. Run manually as root:"
    echo "  apt-get update"
    echo "  apt-get install -y ${pkgs[*]}"
    exit 1
  fi

  info "Installing OS packages: ${pkgs[*]}"
  sudo apt-get update
  sudo apt-get install -y "${pkgs[@]}"
}


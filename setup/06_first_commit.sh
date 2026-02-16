#!/usr/bin/env bash
# setup/06_first_commit.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! command -v git >/dev/null 2>&1; then
  echo "ERROR: git not installed." >&2
  exit 1
fi

if [ ! -d .git ]; then
  git init
fi

git add -A

if [ -n "$(git status --porcelain)" ]; then
  git commit -m "Initial scaffold + Phase 2 DB + UI"
  echo "Committed."
else
  echo "Nothing to commit."
fi

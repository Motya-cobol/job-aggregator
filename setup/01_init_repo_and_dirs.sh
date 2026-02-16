#!/usr/bin/env bash
# setup/01_init_repo_and_dirs.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d "./setup" ] || [ ! -f "./setup/01_init_repo_and_dirs.sh" ]; then
  echo "ERROR: Must be run from repo root (contains ./setup)." >&2
  exit 1
fi

echo "Initializing directory structure..."
mkdir -p src/app/presentation/{routes,templates,static}
mkdir -p src/app/infrastructure
mkdir -p data
echo "Done: directories created."

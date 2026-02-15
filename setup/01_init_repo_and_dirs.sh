#!/usr/bin/env bash
# Initializes repo directories. Safety: must be run from repo root.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [ "$(pwd)" != "$ROOT_DIR" ]; then
  echo "ERROR: This script must be run from the repo root." >&2
  echo "Expected repo root: $ROOT_DIR" >&2
  echo "Your current dir:   $(pwd)" >&2
  echo "" >&2
  echo "Run:" >&2
  echo "  cd "$ROOT_DIR" && ./setup/01_init_repo_and_dirs.sh" >&2
  exit 1
fi

# Minimal sanity check: ensure this script is in ./setup
if [ ! -f "./setup/01_init_repo_and_dirs.sh" ]; then
  echo "ERROR: Could not confirm repo layout (missing ./setup/01_init_repo_and_dirs.sh)." >&2
  echo "Are you in the correct directory?" >&2
  exit 1
fi

echo "Initializing git repo (if needed)..."
if [ ! -d .git ]; then
  git init
fi

echo "Creating directory structure..."
mkdir -p setup
mkdir -p src/app/presentation/routes
mkdir -p src/app/presentation/templates/partials
mkdir -p src/app/presentation/static
mkdir -p src/app/domain
mkdir -p src/app/application/use_cases
mkdir -p src/app/ports
mkdir -p src/app/infrastructure/db/sqlite
mkdir -p src/app/infrastructure/search
mkdir -p src/app/infrastructure/connectors
mkdir -p src/app/scripts
mkdir -p tests
mkdir -p data

echo "Creating __init__.py files..."
touch src/app/__init__.py
touch src/app/presentation/__init__.py
touch src/app/presentation/routes/__init__.py
touch src/app/domain/__init__.py
touch src/app/application/__init__.py
touch src/app/application/use_cases/__init__.py
touch src/app/ports/__init__.py
touch src/app/infrastructure/__init__.py
touch src/app/infrastructure/db/__init__.py
touch src/app/infrastructure/db/sqlite/__init__.py
touch src/app/infrastructure/search/__init__.py
touch src/app/infrastructure/connectors/__init__.py

echo "Done: repo initialized + folders created."

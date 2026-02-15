#!/usr/bin/env bash
set -euo pipefail

echo "Creating initial git commit..."
git add .

if ! git commit -m "Initial scaffold: FastAPI + Jinja2 server-rendered UI"; then
  echo
  echo "If commit failed due to identity, set:"
  echo "  git config --global user.name \"Your Name\""
  echo "  git config --global user.email \"you@example.com\""
  exit 1
fi

echo "Done: committed."

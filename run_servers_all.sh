#!/usr/bin/env bash
# run_servers_all.sh
# Unified runtime entrypoint for local development services.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

# Current stack has one runtime service (FastAPI app server).
exec bash ./setup/run_app_server.sh

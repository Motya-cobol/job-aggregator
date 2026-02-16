#!/usr/bin/env bash
# setup/02_write_base_files.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Writing base repo files..."

cat > .gitignore <<'EOF'
.venv/
__pycache__/
*.pyc
*.pyo
*.pyd
*.sqlite3
*.db
.env
.DS_Store
.coverage
.pytest_cache/
dist/
build/
EOF

cat > .env.example <<'EOF'
APP_HOST=127.0.0.1
APP_PORT=8000
DB_PATH=./data/jobs.sqlite3
USER_AGENT=LocalJobAggregator/0.1 (+local)
EOF

cat > requirements.txt <<'EOF'
fastapi>=0.110
uvicorn>=0.27
jinja2>=3.1
python-multipart>=0.0.9
pydantic-settings>=2.2
requests>=2.31
feedparser>=6.0
beautifulsoup4>=4.12
apscheduler>=3.10
EOF

cat > README.md <<'EOF'
# Job Aggregator (Local-First)

Local job search aggregator (Health Informatics, Canada).

- FastAPI + server-rendered Jinja2 templates
- Local DB (SQLite first; Postgres later)
- Stable ingestion via RSS/JSON/ATS APIs (headless browsing optional later)

## Quick start
```bash
./run_setup_all.sh
./setup/07_run_dev_server.sh
```

Open:
- http://127.0.0.1:8000
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/sources
EOF

echo "Done: base files written."

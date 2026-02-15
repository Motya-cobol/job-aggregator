#!/usr/bin/env bash
# Writes .gitignore, README.md, .env.example, requirements.txt.
set -euo pipefail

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

cat > README.md <<'EOF'
# Job Aggregator (Local-First)

Local job search aggregator (Health Informatics, Canada).

- FastAPI + server-rendered Jinja2 templates
- Local DB (SQLite first; Postgres later)
- Stable ingestion via RSS/JSON/ATS APIs (headless browsing optional later)

## Run locally
```bash
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir src --reload
```

Open: http://127.0.0.1:8000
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

echo "Done: base files written."

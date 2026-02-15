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

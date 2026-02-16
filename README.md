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

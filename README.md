# Job Aggregator (Local-First)

Local job search aggregator (Health Informatics, Canada).

- FastAPI + server-rendered Jinja2 templates
- Local DB (SQLite first; Postgres later)
- Stable ingestion via RSS/JSON/ATS APIs (headless browsing optional later)
- Connectors currently include `RSS`, `SMARTRECRUITERS`, and `NJOYN_XWEB`

## Quick start
```bash
./run_setup_all.sh
./setup/init_db.sh
./run_servers_all.sh
```

Checks:
```bash
./setup/check_all.sh
```

Open:
- http://127.0.0.1:8000
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/sources

Tip:
- In `/sources`, use **Auto-Detect Source** with a human careers URL to prefill connector settings.

Important:
- Some sites (including some Njoyn hosts) apply bot protection to non-browser clients.
- Browser access can work while backend ingestion (`requests`) is blocked.
- In that case `/sources` run errors now surface an explicit actionable message.

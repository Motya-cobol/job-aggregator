# Job Aggregator (Local-First)

Local-first job ingestion and tracking system built for iterative extension.  
It is intentionally lightweight: FastAPI + Jinja + SQLite, no cloud dependency, no headless browser required for baseline operation.

## What This Repo Does (Current State)

- Manages job sources in SQLite (`sources` table) via `/sources`.
- Supports source discovery from a human URL and saves detected machine-ingest configuration.
- Runs source ingestion synchronously from the UI (`Run now`).
- Normalizes/upserts jobs with deterministic `job_hash`.
- Indexes job content in SQLite FTS5 (`jobs_fts`) for `/jobs` full-text search.
- Stores ingestion run stats/errors in `ingestion_runs`.

Implemented source kinds:
- `RSS`
- `SMARTRECRUITERS`
- `NJOYN_XWEB`

Implemented discovery detectors:
- `smartrecruiters_detector`
- `njoyn_xweb_detector`
- `rss_detector`
- deterministic known mapping (`forms.uhn.ca/UHNCareers` -> SmartRecruiters)

## Stack

- Backend: FastAPI
- Templates/UI: Jinja2 (server-rendered)
- DB: SQLite + FTS5 + triggers
- HTTP: `requests`
- Parsing: `feedparser`, `BeautifulSoup`
- Runtime/setup: bash scripts in `setup/`

## End-to-End Flow

1. User enters/pastes a source URL in `/sources`.
2. `source_discovery` detects kind and normalized `base_url` + `config_json`.
3. Source is saved in `sources`.
4. User runs ingestion (`POST /sources/{id}/run`).
5. Connector registry dispatches by `source.kind`.
6. Connector executes list fetch/parse and optional detail fetch/normalize.
7. `ingest_source` upserts jobs and records run metrics.
8. Jobs are searchable in `/jobs` through `jobs_fts`.

## Connector Behavior

### `RSS`
- Feed ingestion via `feedparser`.
- Handles publisher-capped feeds with optional generic augmentation from paginated human listing HTML.
- Fallback is enabled via config defaults for auto-detected RSS sources.

Typical config keys:
- `human_url`
- `html_fallback` (bool)
- `rss_min_items` (default `25`)
- `max_pages` (default `20`)
- `max_detail_fetch` (default `200`)

### `SMARTRECRUITERS`
- Ingests from ATS Posting API (list + detail).
- Supports `company_identifier` and optional `smarttoken`.

Typical config keys:
- `company_identifier` (required)
- `smarttoken` (optional)
- `query`, `limit`, `max_pages` (optional)

### `NJOYN_XWEB`
- Parses Njoyn `xweb.asp` listing/detail pages.
- Normalizes job fields including title, location, posting date, description.
- Detects bot-manager/challenge responses and raises explicit actionable errors.

Typical config keys:
- `max_pages` (default `10`)
- `max_detail_fetch` (default `200`)
- `user_agent` (optional)
- `human_url` (stored by discovery)

## Routing Surface

- `GET /`
- `GET /health`
- `GET /sources`
- `GET /sources/new`
- `GET /sources/{id}/edit`
- `POST /sources/save`
- `POST /sources/{id}/toggle`
- `POST /sources/{id}/delete`
- `POST /sources/{id}/run`
- `POST /sources/discover`
- `POST /sources/discover-save`
- `GET /jobs`
- `GET /jobs/{id}`

## Repository Layout

- `src/app/main.py`: app bootstrap
- `src/app/presentation/routes/`: FastAPI route modules
- `src/app/presentation/templates/`: server-rendered HTML
- `src/app/application/use_cases/`: orchestration (`discover_source`, `ingest_source`)
- `src/app/domain/`: normalized model (`JobPosting`)
- `src/app/infrastructure/connectors/`: source kind connectors + registry
- `src/app/infrastructure/discovery/`: detector modules + discovery orchestration
- `src/app/infrastructure/db/sqlite/`: schema, connection, repositories
- `setup/`: setup/run/smoke/check scripts
- `tests/`: deterministic tests and live debug scripts
- `docs/`: architecture, roadmap, connector contracts, and future plans

## Quick Start

```bash
./run_setup_all.sh
./setup/init_db.sh
./run_servers_all.sh
```

Open:
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/sources`
- `http://127.0.0.1:8000/jobs`

## Validation and Debugging

Unified checks:
```bash
./setup/check_all.sh
```

Include optional network NJOYN smoke:
```bash
RUN_NETWORK_SMOKE=1 ./setup/check_all.sh
```

Focused scripts:
```bash
python tests/test_njoyn_xweb.py
python tests/test_rss_html_fallback.py
python tests/debug_njoyn_live.py --url "<njoyn_url>"
python tests/debug_rss_source.py --url "<rss_or_feed_url>"
```

Useful DB checks:
```bash
sqlite3 data/jobs.sqlite3 "select id,name,kind,last_success_at,last_error from sources order by id;"
sqlite3 data/jobs.sqlite3 "select id,source_id,fetched_count,parsed_count,upserted_count,error from ingestion_runs order by id desc limit 20;"
sqlite3 data/jobs.sqlite3 "select source_id,count(*) from jobs group by source_id order by source_id;"
```

## Operational Caveats

- Some sites (notably some Njoyn deployments) can serve jobs in browser sessions but block plain HTTP clients via WAF/challenge flows.
- Connector behavior is explicit by design: blocked responses should surface actionable errors, not silent zero parsing.
- Some RSS feeds are hard-capped by publisher (for example 10 items). RSS fallback attempts to recover broader coverage via paginated human listings when possible.

## Forking Guide

Recommended sequence for new maintainers:
1. Run `./setup/check_all.sh`.
2. Read `AGENTS.md`.
3. Read docs in order:
   - `docs/ARCHITECTURE.md`
   - `docs/ROADMAP.md`
   - `docs/CONNECTORS.md`
   - `docs/REQUIREMENTS.md`
   - `docs/INGESTION_ACCESS_PLAN.md`
4. Add a source via `/sources`, run ingestion, verify `/jobs`.
5. Add/extend one connector or detector at a time; keep orchestration thin.

Extension rules:
- Connector logic lives in `src/app/infrastructure/connectors/<kind>.py`.
- Discovery heuristics live in dedicated detector modules.
- Keep `source_discovery.py` and `registry.py` as dispatch/orchestration, not parser logic.
- Update docs whenever behavior, config contract, or operational assumptions change.

## Future Plan Already Documented

Planned but not fully implemented yet (see `docs/INGESTION_ACCESS_PLAN.md`):
- Access policy/state in DB (`DIRECT_HTTP`, `API`, `BROWSER_ASSISTED`).
- Structured blocked-source error codes + backoff.
- Machine-endpoint promotion (`config_json.base_url_machine`) before scraping.
- Optional browser-assisted adapter as explicit opt-in phase.

## Documentation Index

- `docs/ARCHITECTURE.md`
- `docs/ROADMAP.md`
- `docs/CONNECTORS.md`
- `docs/NJOYN_XWEB.md`
- `docs/SMARTRECRUITERS.md`
- `docs/REQUIREMENTS.md`
- `docs/INGESTION_ACCESS_PLAN.md`
- `docs/DEV_COMMANDS.md`
- `docs/CODEX_TASK_PROMPT.md`

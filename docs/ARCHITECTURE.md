# Architecture (Current: Phase 3 with ATS connectors)

## Purpose
A local-first job aggregator that:
1) stores job sources in SQLite (data-driven),
2) validates DB health + schema + FTS,
3) provides a minimal UI to manage sources,
4) ingests jobs synchronously (RSS, SmartRecruiters ATS API, and Njoyn XWEB HTML) and browses/searches them via UI.

## “Diagram in words”

### User Interface Layer (Browser)
- User opens pages in a normal web browser.
- UI is server-rendered HTML (Jinja2). No heavy JS.

### Web App Layer (FastAPI)
- `FastAPI` routes in `src/app/presentation/routes/`
- Uses `Jinja2Templates` in `app.state.templates`

Implemented routes:
- `GET /` — Home placeholder
- `GET /health` — Checks DB opens, schema exists, FTS exists
- `GET /sources` — List sources
- `GET /sources/new` — New source form
- `GET /sources/{id}/edit` — Edit form
- `POST /sources/save` — Insert/update
- `POST /sources/{id}/toggle` — Enable/disable
- `POST /sources/{id}/delete` — Delete source and dependent ingested records
- `POST /sources/{id}/run` — Run synchronous ingestion for one source
- `POST /sources/discover` — Detect source kind/config from human URL
- `POST /sources/discover-save` — Save detected source into DB
- `GET /jobs` — Jobs list with optional FTS query + filters (`source_id`, `status`)
- `GET /jobs/{id}` — Job detail

### Persistence Layer (SQLite)
- `src/app/infrastructure/db/sqlite/connection.py`
  - Opens SQLite file
  - PRAGMAs: foreign_keys=ON, WAL mode, synchronous=NORMAL
- `src/app/infrastructure/db/sqlite/schema.py`
  - Creates tables + indexes + `jobs_fts` (FTS5)
  - Triggers keep `jobs_fts` synced with `jobs`
- `src/app/infrastructure/db/sqlite/repositories/sources_repo.py`
  - CRUD helper functions for `sources`
- `src/app/infrastructure/db/sqlite/repositories/jobs_repo.py`
  - ingestion run begin/end helpers
  - job upsert by stable `job_hash`
  - jobs list/detail queries with optional FTS `MATCH`

### Domain + Ingestion Layer
- `src/app/domain/job_posting.py`
  - normalized `JobPosting` model
  - deterministic `compute_job_hash(...)`
  - optional connector-provided canonical hash key support
- `src/app/infrastructure/connectors/registry.py`
  - connector dispatch by source kind
- `src/app/infrastructure/connectors/rss.py`
  - RSS fetch/parse using `feedparser`
  - generic fallback: when RSS feed is capped and `human_url` is available, augment from paginated human listing HTML
- `src/app/infrastructure/connectors/smartrecruiters.py`
  - SmartRecruiters ATS Posting API list/detail fetch and normalization
  - description ingestion from SmartRecruiters detail payload and posting URL fallback (no headless)
- `src/app/infrastructure/connectors/njoyn_xweb.py`
  - Njoyn `xweb.asp` list/detail fetch and normalization
  - capped listing/detail fetch via connector config
  - explicit bot-protection guards (Radware/hCaptcha/redirect checks) with actionable error messages
- `src/app/application/use_cases/ingest_source.py`
  - synchronous ingestion orchestration: fetch -> parse -> upsert -> run stats
- `src/app/application/use_cases/discover_source.py`
  - source discovery orchestration from human URLs
- `src/app/infrastructure/discovery/source_discovery.py`
  - discovery orchestrator (validation + known mappings + detector dispatch)
- `src/app/infrastructure/discovery/known_sources.py`
  - deterministic known-site mappings (currently UHN human URL -> SmartRecruiters API source config)
- `src/app/infrastructure/discovery/smartrecruiters_detector.py`
  - SmartRecruiters detection heuristics from URL/HTML/script references
- `src/app/infrastructure/discovery/rss_detector.py`
  - RSS/Atom detection heuristics from content-type/XML/link tags
  - includes default config for capped-feed HTML fallback augmentation
- `src/app/infrastructure/discovery/njoyn_xweb_detector.py`
  - Njoyn URL signature detection and listing URL normalization
  - pattern for future detector files (Greenhouse/Lever/Workday)

### Installation / Setup Layer (Bash)
- Setup scripts are dependency-focused (no scaffold/file generation).
- `run_setup_all.sh` performs:
  - prerequisite checks (Python 3.10+, venv/pip, sqlite3, FTS5)
  - optional Debian-like package installation via `AUTO_INSTALL_OS_DEPS=1`
  - virtualenv creation/update and `requirements.txt` installation
  - basic smoke import check
- Runtime scripts are separate:
  - `setup/init_db.sh` initializes DB schema
  - `setup/run_app_server.sh` starts FastAPI dev server
  - `run_servers_all.sh` unified runtime entrypoint

## What exists vs. what’s next
Exists:
- Stable web shell + DB schema + sources UI + health checks
- Synchronous ingestion for RSS, SmartRecruiters, and Njoyn XWEB sources (manual "Run now")
- Auto-detect source setup from human URL for SmartRecruiters, Njoyn XWEB, and RSS
- Discovery failures render inline message in `/sources` while keeping HTTP status `200`
- Jobs list/detail UI with FTS-backed search
- Job detail description supports plain text, URL fallback, and rendered HTML when stored
- NJOYN blocked-source runs now report explicit cause in `sources.last_error` (bot manager redirect/challenge)

Not implemented yet:
- Additional connectors beyond RSS/SmartRecruiters/Njoyn (JSON API, ATS-specific, HTML fallback)
- Additional discovery detectors beyond SmartRecruiters/Njoyn/RSS (Greenhouse, Lever, Workday)
- Keyword rules engine and scoring
- Application pipeline UI

## Operational note: bot protection
- Certain sources can return anti-bot challenge pages to plain HTTP clients (`requests`, `curl`) while normal browsers still load jobs.
- For NJOYN, ingestion detects these responses and raises clear run errors instead of silently parsing `0` jobs.
- This behavior is by design to make source/network blockers diagnosable from `/sources` and DB run logs.

## Planned architecture extension (access modes)
Reference: `docs/INGESTION_ACCESS_PLAN.md`

Planned source policy model:
- `access_mode`: `DIRECT_HTTP`, `API`, `BROWSER_ASSISTED`
- `access_state`: `READY`, `BROWSER_ASSISTED_REQUIRED`, `BACKOFF`

Planned behavior:
- NJOYN sources begin in `DIRECT_HTTP`.
- When WAF/challenge blocks are detected, source is marked `BROWSER_ASSISTED_REQUIRED` and backoff is applied.
- When a machine endpoint is discovered, source is promoted to `API` mode and `config_json.base_url_machine` is used.

# Architecture (Current: Phase 3 with ATS connectors)

## Purpose
A local-first job aggregator that:
1) stores job sources in SQLite (data-driven),
2) validates DB health + schema + FTS,
3) provides a minimal UI to manage sources,
4) ingests jobs synchronously (RSS and SmartRecruiters ATS API) and browses/searches them via UI.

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
- `src/app/infrastructure/connectors/registry.py`
  - connector dispatch by source kind
- `src/app/infrastructure/connectors/rss.py`
  - RSS fetch/parse using `feedparser`
- `src/app/infrastructure/connectors/smartrecruiters.py`
  - SmartRecruiters ATS Posting API list/detail fetch and normalization
  - description ingestion from SmartRecruiters detail payload and posting URL fallback (no headless)
- `src/app/application/use_cases/ingest_source.py`
  - synchronous ingestion orchestration: fetch -> parse -> upsert -> run stats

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
- Synchronous ingestion for RSS and SmartRecruiters sources (manual "Run now")
- Jobs list/detail UI with FTS-backed search
- Job detail description supports plain text, URL fallback, and rendered HTML when stored

Not implemented yet:
- Additional connectors beyond RSS (JSON API, ATS-specific, HTML fallback)
- Keyword rules engine and scoring
- Application pipeline UI

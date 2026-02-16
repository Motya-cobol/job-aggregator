# AGENTS.md — Job Aggregator (Local-First)
Always read docs/ARCHITECTURE.md and docs/ROADMAP.md before implementing changes.

You are Codex working inside a local-first Python repo. Read `AGENTS.md` first and follow it.

## JS-rendered sources (clarification)
Some org career pages are JavaScript-rendered (e.g., `forms.uhn.ca/UHNCareers`). We will not use headless browsing for these in Phase 3.
Instead, we treat such pages as **human URLs** and ingest from the underlying ATS APIs (SmartRecruiters, etc.).
See `docs/REQUIREMENTS.md` and `docs/SMARTRECRUITERS.md`.

## Context (what already exists)
This repo already implements:
- FastAPI app with server-rendered Jinja2 templates (minimal JS)
- SQLite DB at `./data/jobs.sqlite3` with tables:
  `sources`, `ingestion_runs`, `jobs`, `tags`, `job_tags`, `rulesets`, `pipeline`
- FTS5 index `jobs_fts` + triggers to sync from `jobs`
- Routes:
  - `/` (home placeholder)
  - `/health` (confirms DB opens + schema exists + FTS exists)
  - `/sources` (+ new/edit forms, toggle, save) — sources are data-driven (not hardcoded)

Setup is fully scripted:
- `setup/check_prereqs.sh` validates python3>=3.10, venv/pip, sqlite3 CLI, Python sqlite3 module, and FTS5 (can optionally install missing deps on Debian-like systems)
- `run_setup_all.sh` installs/checks dependencies only (no scaffold generation)

How to run:
- `./run_setup_all.sh`
- `./setup/init_db.sh`
- `./run_servers_all.sh`
- open `http://127.0.0.1:8000/health` and `/sources`

Smoke tests:
- `./setup/smoke_test.sh`
- `./setup/smoke_routes.sh`

## Current implementation status
Phase 3 is implemented in this repo:
- RSS and SmartRecruiters connectors
- synchronous source ingestion from `/sources`
- jobs list/detail UI with FTS search
- source delete support
- setup/runtime scripts simplified and dependency-focused

### Route summary (current)
- `GET /`
- `GET /health`
- `GET /sources`
- `GET /sources/new`
- `GET /sources/{id}/edit`
- `POST /sources/save`
- `POST /sources/{id}/toggle`
- `POST /sources/{id}/delete`
- `POST /sources/{id}/run`
- `GET /jobs`
- `GET /jobs/{id}`

### Validation
- `./setup/smoke_test.sh` passes
- `./setup/smoke_routes.sh` passes
- Manual checks:
  - Add a source in `/sources`
  - Click `Run now`
  - Jobs appear in `/jobs`
  - `/jobs?q=informatic*` returns FTS matches
  - `/jobs/{id}` shows description text, URL fallback, or rendered HTML when available

### Ongoing guidance
- Keep code modular:
  - domain models/pure logic (new `src/app/domain/`)
  - infrastructure (connectors + db repos)
  - presentation (routes/templates)
- Update docs if you change architecture: `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.

# AGENTS.md — Job Aggregator (Local-First)
Always read docs/ARCHITECTURE.md and docs/ROADMAP.md before implementing changes.
For ingestion-access/WAF work, also read `docs/INGESTION_ACCESS_PLAN.md`.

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
- `./setup/smoke_njoyn.sh` (optional network-dependent NJOYN smoke)
- `./setup/check_all.sh` (single local validation entrypoint)

## Current implementation status
Phase 3 is implemented in this repo:
- RSS, SmartRecruiters, and NJOYN_XWEB connectors
- RSS connector includes generic human-page fallback augmentation for capped feeds when `config_json.human_url` exists
- synchronous source ingestion from `/sources`
- jobs list/detail UI with FTS search
- source delete support
- setup/runtime scripts simplified and dependency-focused
- Phase 4.1 baseline: source auto-discovery from human URL (SmartRecruiters + NJOYN_XWEB + RSS)
  - includes known-source fallback mapping for `forms.uhn.ca/UHNCareers` -> SmartRecruiters API config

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
- `POST /sources/discover`
- `POST /sources/discover-save`
- `GET /jobs`
- `GET /jobs/{id}`

### Validation
- `./setup/smoke_test.sh` passes
- `./setup/smoke_routes.sh` passes
- `python tests/test_njoyn_xweb.py` passes (discovery + connector unit coverage)
- `python tests/test_rss_html_fallback.py` passes (generic RSS fallback coverage)
- Manual checks:
  - Add a source in `/sources`
  - Click `Run now`
  - Jobs appear in `/jobs`
  - `/jobs?q=informatic*` returns FTS matches
  - `/jobs/{id}` shows description text, URL fallback, or rendered HTML when available
  - `/sources` auto-detect works for known human URLs (SmartRecruiters/NJOYN_XWEB/RSS), including UHN mapping
  - RSS sources with capped feeds can be augmented from paginated human listings when configured

### NJOYN operational caveat (important)
- Some Njoyn hosts are protected by Radware Bot Manager / hCaptcha.
- Browser access can succeed while `requests`/`curl` are challenged or redirected.
- Connector behavior now fails fast with explicit source error when blocked, including:
  - `Blocked by Radware Bot Manager (validate.perfdrive.com redirect)`
  - `NJOYN source resolved to unexpected destination content`
- Use `python tests/debug_njoyn_live.py --url "<njoyn url>"` to inspect live fetch/parse behavior.
- If blocked, ingestion from plain `requests` cannot proceed from that IP/network without allowlisting or alternate upstream feed/API.

### RSS operational note
- Some RSS feeds expose only a small capped subset with no feed pagination metadata.
- Use `python tests/debug_rss_source.py --url "<rss url>"` to confirm whether feed pagination exists.
- If capped, rely on `config_json.human_url` + RSS HTML fallback augmentation.

### Planned implementation (must preserve)
- `docs/INGESTION_ACCESS_PLAN.md` defines the future implementation plan:
  - Phase A: structured errors + backoff
  - Phase B: machine-endpoint discovery first
  - Phase C: optional browser-assisted adapter
- Plan includes exact DB/config draft changes, including:
  - `sources.access_mode` values: `DIRECT_HTTP`, `API`, `BROWSER_ASSISTED`
  - `sources.access_state` with `BROWSER_ASSISTED_REQUIRED` signaling for blocked NJOYN sources
  - `config_json.base_url_machine` for machine endpoint promotion

### Ongoing guidance
- Keep code modular:
  - domain models/pure logic (new `src/app/domain/`)
  - infrastructure (connectors + db repos)
  - presentation (routes/templates)
- Update docs if you change architecture: `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.

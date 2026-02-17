# Codex Continuation Notes

## Canonical docs location
Use `docs/` as the single source of truth.
Do not create or use a separate `doc/` directory.

## Read first before coding
1. `AGENTS.md`
2. `docs/ARCHITECTURE.md`
3. `docs/ROADMAP.md`
4. `docs/REQUIREMENTS.md`
5. `docs/CONNECTORS.md`
6. `docs/SMARTRECRUITERS.md`
7. `docs/NJOYN_XWEB.md`
8. `docs/INGESTION_ACCESS_PLAN.md` (for planned WAF/access-mode implementation)

## Current project focus
- Local-first FastAPI app with SQLite and server-rendered templates.
- JS-rendered career pages are supported via ATS APIs (SmartRecruiters), not headless browsing.
- NJOYN XWEB connector + discovery is implemented with explicit blocked-source diagnostics.
- Keep dependencies lightweight and avoid ORM/headless tooling unless explicitly requested.
- Setup scripts are dependency-only; runtime scripts are separate.
- Source auto-discovery includes known-source fallback mapping (UHN) and generic lightweight detectors.

## Detector extension rule
- Add new ATS discovery logic as separate modules in `src/app/infrastructure/discovery/` (e.g., `greenhouse_detector.py`, `lever_detector.py`, `workday_detector.py`).
- Keep `source_discovery.py` as orchestration only (validation, fetch, dispatch), not a monolithic detector implementation.

## Current routes
- `GET /`, `GET /health`
- `GET /sources`, `GET /sources/new`, `GET /sources/{id}/edit`
- `POST /sources/save`, `POST /sources/{id}/toggle`, `POST /sources/{id}/delete`, `POST /sources/{id}/run`
- `POST /sources/discover`, `POST /sources/discover-save`
- `GET /jobs`, `GET /jobs/{id}`

## Validation checklist for changes
- `./setup/smoke_test.sh`
- `./setup/smoke_routes.sh`
- `python tests/test_njoyn_xweb.py` (when NJOYN connector/discovery code changes)
- `python tests/test_rss_html_fallback.py` (when RSS fallback/augmentation changes)
- `./setup/check_all.sh`

## NJOYN debugging checklist
- Run `python tests/debug_njoyn_live.py --url "<njoyn url>"`.
- If response is redirected to `validate.perfdrive.com` or returns challenge HTML, treat as upstream bot-protection block.
- Ensure failures are explicit in `/sources` and DB (`sources.last_error`, `ingestion_runs.error`), not silent zero parsing.

## RSS debugging checklist
- Run `python tests/debug_rss_source.py --url "<rss url>"`.
- If feed is capped (e.g., 10 items, no `rel=next`/OpenSearch hints), treat feed as limited publisher output.
- For RSS-detected sources with `human_url`, use generic paginated HTML augmentation via RSS connector config.

## Local run flow
1. `./run_setup_all.sh`
2. `./setup/init_db.sh`
3. `./run_servers_all.sh`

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

## Current project focus
- Local-first FastAPI app with SQLite and server-rendered templates.
- JS-rendered career pages are supported via ATS APIs (SmartRecruiters), not headless browsing.
- Keep dependencies lightweight and avoid ORM/headless tooling unless explicitly requested.

## Validation checklist for changes
- `./setup/smoke_test.sh`
- `./setup/smoke_routes.sh`

## Local run flow
1. `./run_setup_all.sh`
2. `./setup/init_db.sh`
3. `./run_servers_all.sh`

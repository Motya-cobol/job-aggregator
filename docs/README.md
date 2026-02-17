# Documentation Index

All project documentation is maintained under `docs/`.

## Core docs
- `ARCHITECTURE.md` - current system design and implemented routes/components.
- `ROADMAP.md` - implemented milestones and next phases.
- `REQUIREMENTS.md` - functional and non-functional requirements.
- `CONNECTORS.md` - connector model, dispatch, and config contract.
- `SMARTRECRUITERS.md` - SmartRecruiters API ingestion details.
- `NJOYN_XWEB.md` - Njoyn XWEB discovery and ingestion details.
- `INGESTION_ACCESS_PLAN.md` - phased WAF/anti-bot resilience plan (DB/config + implementation phases).
- `DEV_COMMANDS.md` - setup/run/smoke command quick reference.
- `CODEX_TASK_PROMPT.md` - continuation checklist for coding sessions.

## Setup and runtime split
- Setup (dependencies only): `./run_setup_all.sh`
- DB init: `./setup/init_db.sh`
- Start runtime services: `./run_servers_all.sh`

## Debug and validation helpers
- `./setup/smoke_njoyn.sh` - optional NJOYN discovery/ingestion/FTS smoke (network-dependent)
- `python tests/test_njoyn_xweb.py` - deterministic NJOYN unit tests (no live network)
- `python tests/debug_njoyn_live.py --url "<njoyn url>"` - live connector debug (prints discovery/fetch/parse diagnostics)
- `python tests/test_rss_html_fallback.py` - deterministic RSS capped-feed fallback tests
- `python tests/debug_rss_source.py --url "<rss url>"` - live RSS feed coverage/pagination diagnostics
- `./setup/check_all.sh` - single local validation entrypoint (with optional network smoke)

## Session continuity
- Keep `AGENTS.md`, `docs/ARCHITECTURE.md`, and `docs/ROADMAP.md` updated whenever behavior changes.

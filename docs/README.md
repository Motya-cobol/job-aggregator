# Documentation Index

All project documentation is maintained under `docs/`.

## Core docs
- `ARCHITECTURE.md` - current system design and implemented routes/components.
- `ROADMAP.md` - implemented milestones and next phases.
- `REQUIREMENTS.md` - functional and non-functional requirements.
- `CONNECTORS.md` - connector model, dispatch, and config contract.
- `SMARTRECRUITERS.md` - SmartRecruiters API ingestion details.
- `DEV_COMMANDS.md` - setup/run/smoke command quick reference.
- `CODEX_TASK_PROMPT.md` - continuation checklist for coding sessions.

## Setup and runtime split
- Setup (dependencies only): `./run_setup_all.sh`
- DB init: `./setup/init_db.sh`
- Start runtime services: `./run_servers_all.sh`

## Session continuity
- Keep `AGENTS.md`, `docs/ARCHITECTURE.md`, and `docs/ROADMAP.md` updated whenever behavior changes.

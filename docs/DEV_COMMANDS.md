# Developer Commands Cheat Sheet

From repo root.

## Full setup
```bash
./run_setup_all.sh
```
What it does now:
- checks OS/runtime prerequisites
- creates/updates `.venv`
- installs Python dependencies from `requirements.txt`
- runs basic import smoke test

Non-interactive OS deps install (Debian/Ubuntu/Mint):
```bash
AUTO_INSTALL_OS_DEPS=1 ./run_setup_all.sh
```

## Start all runtime services
```bash
./run_servers_all.sh
```

## Run app server only
```bash
./setup/run_app_server.sh
```

## Smoke tests
```bash
./setup/smoke_test.sh
./setup/smoke_routes.sh
# Optional network smoke for NJOYN discovery + ingest + FTS:
./setup/smoke_njoyn.sh
# Deterministic NJOYN unit coverage:
python tests/test_njoyn_xweb.py
# Deterministic RSS capped-feed fallback coverage:
python tests/test_rss_html_fallback.py
# Live RSS feed diagnostics (count/pagination/variants):
python tests/debug_rss_source.py --url "https://careers.deloitte.ca/services/rss/category/?catid=9604300"
# Live NJOYN debug (prints discovery/fetch/parse diagnostics):
python tests/debug_njoyn_live.py --url "https://clients.njoyn.com/cl3/xweb/xweb.asp?CLID=53103&page=joblisting&lang=1"
# Unified local checks:
./setup/check_all.sh
# Include network-dependent NJOYN smoke in unified checks:
RUN_NETWORK_SMOKE=1 ./setup/check_all.sh
```

## DB inspection helpers
```bash
sqlite3 data/jobs.sqlite3 "select id,name,kind,last_success_at,last_error from sources order by id;"
sqlite3 data/jobs.sqlite3 "select id,source_id,fetched_count,parsed_count,upserted_count,error from ingestion_runs order by id desc limit 20;"
sqlite3 data/jobs.sqlite3 "select source_id,count(*) from jobs group by source_id order by source_id;"
```

## Initialize/reset DB schema
```bash
./setup/init_db.sh
```

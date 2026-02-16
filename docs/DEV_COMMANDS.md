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
```

## Initialize/reset DB schema
```bash
./setup/init_db.sh
```

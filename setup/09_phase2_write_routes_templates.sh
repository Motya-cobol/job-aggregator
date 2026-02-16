#!/usr/bin/env bash
# setup/09_phase2_write_routes_templates.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Phase 2/2: Writing routes + templates and updating main.py..."

mkdir -p src/app/presentation/routes src/app/presentation/templates src/app/presentation/static

cat > src/app/presentation/routes/health.py <<'EOF'
from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Request

from app.settings import Settings
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.schema import init_db, schema_health

router = APIRouter()

@router.get("/health")
def health(request: Request):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings
    db_path = Path(settings.db_path).expanduser().resolve()

    conn = connect(str(db_path))
    init_db(conn)
    health = schema_health(conn)
    conn.close()

    db_exists = db_path.exists()
    db_size = db_path.stat().st_size if db_exists else 0

    return templates.TemplateResponse(
        "health.html",
        {
            "request": request,
            "title": "Health",
            "db_path": str(db_path),
            "db_exists": db_exists,
            "db_size": db_size,
            "tables_ok": health["tables_ok"],
            "fts_ok": health["fts_ok"],
        },
    )
EOF

cat > src/app/presentation/routes/sources.py <<'EOF'
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.settings import Settings
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.schema import init_db
from app.infrastructure.db.sqlite.repositories.sources_repo import (
    get_source, list_sources, toggle_source, upsert_source
)

router = APIRouter()

KIND_OPTIONS = ["RSS", "JSON_API", "GREENHOUSE", "LEVER", "HTML_SIMPLE"]

def _to_int(v: Optional[str], default: int) -> int:
    try:
        return int(v) if v is not None and str(v).strip() != "" else default
    except Exception:
        return default

@router.get("/sources")
def sources_list(request: Request):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    sources = list_sources(conn)
    conn.close()

    return templates.TemplateResponse(
        "sources_list.html",
        {"request": request, "title": "Sources", "sources": sources},
    )

@router.get("/sources/new")
def sources_new(request: Request):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "source_edit.html",
        {"request": request, "title": "New Source", "kind_options": KIND_OPTIONS, "source": None},
    )

@router.get("/sources/{source_id}/edit")
def sources_edit(request: Request, source_id: int):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    src = get_source(conn, source_id)
    conn.close()

    return templates.TemplateResponse(
        "source_edit.html",
        {"request": request, "title": "Edit Source", "kind_options": KIND_OPTIONS, "source": src},
    )

@router.post("/sources/save")
async def sources_save(request: Request):
    settings: Settings = request.app.state.settings
    form = await request.form()

    source_id_raw = form.get("id")
    source_id = _to_int(source_id_raw, default=0)
    source_id = source_id if source_id > 0 else None

    name = str(form.get("name") or "").strip()
    kind = str(form.get("kind") or "").strip()
    base_url = str(form.get("base_url") or "").strip()
    enabled = 1 if form.get("enabled") in ("on", "1", "true", "yes") else 0
    scan_interval_minutes = _to_int(form.get("scan_interval_minutes"), default=360)
    config_json = str(form.get("config_json") or "{}").strip() or "{}"

    if not name or not kind or not base_url:
        return RedirectResponse(url="/sources/new", status_code=303)

    conn = connect(settings.db_path)
    init_db(conn)
    upsert_source(
        conn, source_id=source_id, name=name, kind=kind, base_url=base_url,
        enabled=enabled, scan_interval_minutes=scan_interval_minutes, config_json=config_json,
    )
    conn.close()

    return RedirectResponse(url="/sources", status_code=303)

@router.post("/sources/{source_id}/toggle")
def sources_toggle(source_id: int, request: Request):
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    toggle_source(conn, source_id)
    conn.close()

    return RedirectResponse(url="/sources", status_code=303)
EOF

cat > src/app/presentation/templates/health.html <<'EOF'
{% extends "base.html" %}
{% block content %}
  <h1>Health</h1>
  <section class="card">
    <p><strong>DB path:</strong> {{ db_path }}</p>
    <p><strong>DB opens:</strong> {{ "Yes" if db_exists else "No" }}</p>
    <p><strong>DB size:</strong> {{ db_size }} bytes</p>
    <hr />
    <p><strong>Schema exists (tables):</strong> {{ "OK" if tables_ok else "NOT OK" }}</p>
    <p><strong>FTS table exists (jobs_fts):</strong> {{ "OK" if fts_ok else "NOT OK" }}</p>
  </section>
{% endblock %}
EOF

cat > src/app/presentation/templates/sources_list.html <<'EOF'
{% extends "base.html" %}
{% block content %}
  <h1>Sources</h1>
  <p><a class="btn" href="/sources/new">New source</a></p>

  <section class="card">
    {% if sources|length == 0 %}
      <p class="muted">No sources yet. Add one.</p>
    {% else %}
      <table class="table">
        <thead>
          <tr>
            <th>Enabled</th><th>Name</th><th>Kind</th><th>Base URL</th>
            <th>Interval (min)</th><th>Last Success</th><th>Last Error</th><th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {% for s in sources %}
            <tr>
              <td>{{ "Yes" if s.enabled == 1 else "No" }}</td>
              <td>{{ s.name }}</td>
              <td>{{ s.kind }}</td>
              <td class="mono">{{ s.base_url }}</td>
              <td>{{ s.scan_interval_minutes }}</td>
              <td class="mono">{{ s.last_success_at if s.last_success_at else "-" }}</td>
              <td class="mono">{{ s.last_error if s.last_error else "-" }}</td>
              <td>
                <a href="/sources/{{ s.id }}/edit">Edit</a>
                <form method="post" action="/sources/{{ s.id }}/toggle" style="display:inline;">
                  <button type="submit" class="linkbtn">
                    {{ "Disable" if s.enabled == 1 else "Enable" }}
                  </button>
                </form>
              </td>
            </tr>
          {% endfor %}
        </tbody>
      </table>
    {% endif %}
  </section>
{% endblock %}
EOF

cat > src/app/presentation/templates/source_edit.html <<'EOF'
{% extends "base.html" %}
{% block content %}
  <h1>{{ "Edit Source" if source else "New Source" }}</h1>

  <section class="card">
    <form method="post" action="/sources/save">
      {% if source %}
        <input type="hidden" name="id" value="{{ source.id }}" />
      {% endif %}

      <label class="label">Name</label>
      <input class="input" name="name" value="{{ source.name if source else '' }}" />

      <label class="label">Kind</label>
      <select class="input" name="kind">
        {% for k in kind_options %}
          {% if source and source.kind == k %}
            <option value="{{ k }}" selected>{{ k }}</option>
          {% else %}
            <option value="{{ k }}">{{ k }}</option>
          {% endif %}
        {% endfor %}
      </select>

      <label class="label">Base URL</label>
      <input class="input" name="base_url" value="{{ source.base_url if source else '' }}" />

      <label class="label">Enabled</label>
      <input type="checkbox" name="enabled" {% if (source and source.enabled == 1) or (not source) %}checked{% endif %} />

      <label class="label">Scan interval (minutes)</label>
      <input class="input" name="scan_interval_minutes" value="{{ source.scan_interval_minutes if source else 360 }}" />

      <label class="label">Config JSON</label>
      <textarea class="input" name="config_json" rows="8">{{ source.config_json if source else '{}' }}</textarea>

      <p style="margin-top:12px;">
        <button class="btn" type="submit">Save</button>
        <a class="btn secondary" href="/sources">Cancel</a>
      </p>
    </form>
  </section>
{% endblock %}
EOF

cat > src/app/presentation/templates/base.html <<'EOF'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <title>{{ title if title else "Job Aggregator" }}</title>
    <link rel="stylesheet" href="/static/styles.css" />
  </head>
  <body>
    <header class="topbar">
      <div class="container">
        <div class="brand">Job Aggregator</div>
        <nav class="nav">
          <a href="/">Home</a>
          <a href="/health">Health</a>
          <a href="/sources">Sources</a>
        </nav>
      </div>
    </header>

    <main class="container">
      {% block content %}{% endblock %}
    </main>
  </body>
</html>
EOF

cat > src/app/presentation/static/styles.css <<'EOF'
:root { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
body { margin: 0; background: #f6f7f9; color: #111; }
.container { max-width: 980px; margin: 0 auto; padding: 16px; }
.topbar { background: white; border-bottom: 1px solid #e6e6e6; }
.brand { font-weight: 700; }
.nav a { margin-left: 12px; color: #333; text-decoration: none; }
.nav a:hover { text-decoration: underline; }
h1 { margin-top: 12px; }
.muted { color: #555; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; font-size: 0.95em; }
.card { background: white; border: 1px solid #e6e6e6; border-radius: 10px; padding: 16px; }
.table { width: 100%; border-collapse: collapse; }
.table th, .table td { text-align: left; padding: 8px; border-bottom: 1px solid #eee; vertical-align: top; }
.label { display: block; margin-top: 10px; font-weight: 600; }
.input { width: 100%; padding: 8px; margin-top: 6px; border: 1px solid #ddd; border-radius: 8px; box-sizing: border-box; background: #fff; }
.btn { display: inline-block; padding: 8px 12px; border-radius: 8px; background: #111; color: #fff; text-decoration: none; border: none; cursor: pointer; }
.btn.secondary { background: #666; }
.linkbtn { background: none; border: none; color: #111; text-decoration: underline; cursor: pointer; padding: 0; }
EOF

cat > src/app/main.py <<'EOF'
from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.settings import Settings
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.schema import init_db

from app.presentation.routes.home import router as home_router
from app.presentation.routes.health import router as health_router
from app.presentation.routes.sources import router as sources_router

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "presentation" / "templates"
STATIC_DIR = BASE_DIR / "presentation" / "static"

app = FastAPI(title="Local Job Aggregator", version="0.2.0")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.state.templates = templates

settings = Settings()
app.state.settings = settings

@app.on_event("startup")
def _startup_init_db() -> None:
    conn = connect(settings.db_path)
    init_db(conn)
    conn.close()

app.include_router(home_router)
app.include_router(health_router)
app.include_router(sources_router)
EOF

echo "Phase 2/2 complete."

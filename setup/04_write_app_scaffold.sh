#!/usr/bin/env bash
# setup/04_write_app_scaffold.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Writing app scaffold..."

mkdir -p src/app/presentation/{routes,templates,static}
mkdir -p src/app/infrastructure

mkdir -p src/app
touch src/app/__init__.py
mkdir -p src/app/presentation
touch src/app/presentation/__init__.py
mkdir -p src/app/presentation/routes
touch src/app/presentation/routes/__init__.py

cat > src/app/presentation/routes/home.py <<'EOF'
from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()

@router.get("/")
def home(request: Request):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "home.html",
        {"request": request, "title": "Home"},
    )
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
        </nav>
      </div>
    </header>

    <main class="container">
      {% block content %}{% endblock %}
    </main>
  </body>
</html>
EOF

cat > src/app/presentation/templates/home.html <<'EOF'
{% extends "base.html" %}
{% block content %}
  <h1>Job Aggregator</h1>
  <p class="muted">Phase 1 scaffold. Phase 2 adds DB health + sources UI.</p>
{% endblock %}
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
EOF

cat > src/app/main.py <<'EOF'
from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.presentation.routes.home import router as home_router

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "presentation" / "templates"
STATIC_DIR = BASE_DIR / "presentation" / "static"

app = FastAPI(title="Local Job Aggregator", version="0.1.0")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.state.templates = templates

app.include_router(home_router)
EOF

echo "Done: app scaffold written."

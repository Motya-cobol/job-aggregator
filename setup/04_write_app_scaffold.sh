#!/usr/bin/env bash
# Writes the FastAPI app + template + CSS. Depends on the directory structure from Script 2
set -euo pipefail

echo "Writing FastAPI + Jinja2 scaffold..."

cat > src/app/main.py <<'EOF'
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.presentation.routes.home import router as home_router

BASE_DIR = Path(__file__).resolve().parent  # .../src/app
TEMPLATES_DIR = BASE_DIR / "presentation" / "templates"
STATIC_DIR = BASE_DIR / "presentation" / "static"

app = FastAPI(title="Local Job Aggregator", version="0.1.0")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.state.templates = templates

app.include_router(home_router)
EOF

cat > src/app/presentation/routes/home.py <<'EOF'
from fastapi import APIRouter, Request

router = APIRouter()

@router.get("/")
def home(request: Request):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "home.html",
        {
            "request": request,
            "title": "Home",
            "app_name": "Local Job Aggregator",
            "message": "Repo scaffold is up. Next: DB schema + sources + ingestion + search.",
        },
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
          <!-- Future: /jobs /sources /runs /rules /tags /pipeline -->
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
  <h1>{{ app_name }}</h1>
  <p class="muted">{{ message }}</p>

  <section class="card">
    <h2>Next steps</h2>
    <ol>
      <li>SQLite schema + FTS5 tables</li>
      <li>Sources UI (add/edit)</li>
      <li>Ingestion run (RSS/JSON/ATS)</li>
      <li>Jobs browse + search + veto/shortlist</li>
    </ol>
  </section>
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
.card { background: white; border: 1px solid #e6e6e6; border-radius: 10px; padding: 16px; }
EOF

echo "Done: app scaffold written."
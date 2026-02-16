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
from app.presentation.routes.jobs import router as jobs_router

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "presentation" / "templates"
STATIC_DIR = BASE_DIR / "presentation" / "static"

app = FastAPI(title="Local Job Aggregator", version="0.4.0")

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
app.include_router(jobs_router)

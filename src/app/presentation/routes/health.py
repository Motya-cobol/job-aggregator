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

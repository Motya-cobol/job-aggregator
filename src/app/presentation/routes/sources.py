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

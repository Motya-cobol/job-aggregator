from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.application.use_cases.discover_source import SourceDiscoveryRequest, discover_source
from app.application.use_cases.ingest_source import ingest_source_now
from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.repositories.sources_repo import (
    delete_source,
    get_source,
    list_sources,
    toggle_source,
    upsert_source,
)
from app.infrastructure.db.sqlite.schema import init_db
from app.settings import Settings

router = APIRouter()

KIND_OPTIONS = [
    "RSS",
    "SMARTRECRUITERS",
    "NJOYN_XWEB",
    "JSON_API",
    "GREENHOUSE",
    "LEVER",
    "HTML_SIMPLE",
]


def _to_int(v: Optional[str], default: int) -> int:
    try:
        return int(v) if v is not None and str(v).strip() != "" else default
    except Exception:
        return default


def _parse_config_json(raw: str) -> dict:
    text = (raw or "").strip() or "{}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Config JSON must be valid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("Config JSON must be a JSON object.")
    return data


def _render_source_form(
    request: Request,
    title: str,
    source: object | None,
    error: str | None = None,
):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "source_edit.html",
        {
            "request": request,
            "title": title,
            "kind_options": KIND_OPTIONS,
            "source": source,
            "error": error or "",
        },
    )


def _source_form_data(
    source_id: int | None,
    name: str,
    kind: str,
    base_url: str,
    enabled: int,
    scan_interval_minutes: int,
    config_json: str,
) -> dict[str, object]:
    return {
        "id": source_id,
        "name": name,
        "kind": kind,
        "base_url": base_url,
        "enabled": enabled,
        "scan_interval_minutes": scan_interval_minutes,
        "config_json": config_json,
    }


def _render_source_form_error(
    request: Request,
    source_id: int | None,
    name: str,
    kind: str,
    base_url: str,
    enabled: int,
    scan_interval_minutes: int,
    config_json: str,
    error: str,
):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "source_edit.html",
        {
            "request": request,
            "title": "Edit Source" if source_id else "New Source",
            "kind_options": KIND_OPTIONS,
            "source": _source_form_data(
                source_id=source_id,
                name=name,
                kind=kind,
                base_url=base_url,
                enabled=enabled,
                scan_interval_minutes=scan_interval_minutes,
                config_json=config_json,
            ),
            "error": error,
        },
        status_code=400,
    )


def _load_sources(settings: Settings):
    conn = connect(settings.db_path)
    try:
        init_db(conn)
        return list_sources(conn)
    finally:
        conn.close()


def _sources_page_context(
    request: Request,
    sources,
    *,
    discovery: object | None = None,
    discovery_error: str = "",
    discovery_human_url: str = "",
    discovery_name: str = "",
):
    return {
        "request": request,
        "title": "Sources",
        "sources": sources,
        "discovery": discovery,
        "discovery_error": discovery_error,
        "discovery_human_url": discovery_human_url,
        "discovery_name": discovery_name,
    }


@router.get("/sources")
def sources_list(request: Request):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings

    sources = _load_sources(settings)
    return templates.TemplateResponse(
        "sources_list.html",
        _sources_page_context(request, sources),
    )


@router.get("/sources/new")
def sources_new(request: Request):
    return _render_source_form(request, title="New Source", source=None)


@router.get("/sources/{source_id}/edit")
def sources_edit(request: Request, source_id: int):
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    src = get_source(conn, source_id)
    conn.close()

    return _render_source_form(request, title="Edit Source", source=src)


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
        return _render_source_form_error(
            request=request,
            source_id=source_id,
            name=name,
            kind=kind,
            base_url=base_url,
            enabled=enabled,
            scan_interval_minutes=scan_interval_minutes,
            config_json=config_json,
            error="Name, Kind, and Base URL are required.",
        )

    try:
        config_data = _parse_config_json(config_json)
    except ValueError as exc:
        return _render_source_form_error(
            request=request,
            source_id=source_id,
            name=name,
            kind=kind,
            base_url=base_url,
            enabled=enabled,
            scan_interval_minutes=scan_interval_minutes,
            config_json=config_json,
            error=str(exc),
        )

    if kind.upper() == "SMARTRECRUITERS":
        company_identifier = str(config_data.get("company_identifier") or "").strip()
        if not company_identifier:
            return _render_source_form_error(
                request=request,
                source_id=source_id,
                name=name,
                kind=kind,
                base_url=base_url,
                enabled=enabled,
                scan_interval_minutes=scan_interval_minutes,
                config_json=config_json,
                error="SMARTRECRUITERS sources require config_json.company_identifier.",
            )
        if "human_url" not in config_data:
            config_data["human_url"] = base_url
        if base_url == str(config_data.get("human_url") or "").strip():
            config_data["human_url"] = base_url
            config_data["base_url_machine"] = (
                f"https://api.smartrecruiters.com/v1/companies/{company_identifier}/postings"
            )
            base_url = str(config_data["base_url_machine"])

    config_json = json.dumps(config_data, ensure_ascii=True, separators=(",", ":"))

    conn = connect(settings.db_path)
    init_db(conn)
    upsert_source(
        conn,
        source_id=source_id,
        name=name,
        kind=kind,
        base_url=base_url,
        enabled=enabled,
        scan_interval_minutes=scan_interval_minutes,
        config_json=config_json,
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


@router.post("/sources/{source_id}/run")
def sources_run(source_id: int, request: Request):
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    try:
        init_db(conn)
        ingest_source_now(conn, source_id=source_id)
    finally:
        conn.close()

    return RedirectResponse(url=f"/jobs?source_id={source_id}", status_code=303)


@router.post("/sources/{source_id}/delete")
def sources_delete(source_id: int, request: Request):
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    try:
        init_db(conn)
        delete_source(conn, source_id)
    finally:
        conn.close()

    return RedirectResponse(url="/sources", status_code=303)


@router.post("/sources/discover")
async def sources_discover(request: Request):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings
    form = await request.form()

    human_url = str(form.get("human_url") or "").strip()
    name = str(form.get("name") or "").strip()

    result = discover_source(SourceDiscoveryRequest(human_url=human_url))
    sources = _load_sources(settings)

    discovery = None
    if result.ok:
        discovery = {
            "kind": result.kind or "",
            "base_url": result.base_url or "",
            "config_json": result.config_json or "{}",
            "confidence": result.confidence,
            "evidence": result.evidence,
            "suggested_name": name or (result.suggested_name or "Auto-detected Source"),
            "human_url": human_url,
        }

    return templates.TemplateResponse(
        "sources_list.html",
        _sources_page_context(
            request,
            sources,
            discovery=discovery,
            discovery_error=result.error or "",
            discovery_human_url=human_url,
            discovery_name=name,
        ),
    )


@router.post("/sources/discover-save")
async def sources_discover_save(request: Request):
    settings: Settings = request.app.state.settings
    form = await request.form()

    name = str(form.get("name") or "").strip()
    kind = str(form.get("kind") or "").strip()
    base_url = str(form.get("base_url") or "").strip()
    config_json = str(form.get("config_json") or "{}").strip() or "{}"
    enabled = 1
    scan_interval_minutes = 360

    if not name or not kind or not base_url:
        return RedirectResponse(url="/sources", status_code=303)

    conn = connect(settings.db_path)
    init_db(conn)
    upsert_source(
        conn,
        source_id=None,
        name=name,
        kind=kind,
        base_url=base_url,
        enabled=enabled,
        scan_interval_minutes=scan_interval_minutes,
        config_json=config_json,
    )
    conn.close()

    return RedirectResponse(url="/sources", status_code=303)

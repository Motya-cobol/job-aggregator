from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Request

from app.infrastructure.db.sqlite.connection import connect
from app.infrastructure.db.sqlite.repositories.jobs_repo import (
    get_job,
    list_jobs,
    list_job_statuses,
)
from app.infrastructure.db.sqlite.repositories.sources_repo import list_sources
from app.infrastructure.db.sqlite.schema import init_db
from app.settings import Settings

router = APIRouter()


@router.get("/jobs")
def jobs_list(
    request: Request,
    q: Optional[str] = None,
    source_id: Optional[int] = None,
    status: Optional[str] = None,
):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    jobs = list_jobs(conn, q=q, source_id=source_id, status=status, limit=200)
    sources = list_sources(conn)
    statuses = list_job_statuses(conn)
    conn.close()

    return templates.TemplateResponse(
        "jobs_list.html",
        {
            "request": request,
            "title": "Jobs",
            "jobs": jobs,
            "sources": sources,
            "statuses": statuses,
            "q": q or "",
            "source_id": source_id,
            "status": status or "",
        },
    )


@router.get("/jobs/{job_id}")
def jobs_detail(request: Request, job_id: int):
    templates = request.app.state.templates
    settings: Settings = request.app.state.settings

    conn = connect(settings.db_path)
    init_db(conn)
    job = get_job(conn, job_id)
    conn.close()

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return templates.TemplateResponse(
        "job_detail.html",
        {"request": request, "title": "Job Detail", "job": job},
    )

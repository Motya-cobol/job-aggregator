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

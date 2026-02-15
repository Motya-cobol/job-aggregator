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

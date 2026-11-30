from fastapi import APIRouter, Query, Request

from app.api.dependencies.briefs import brief_answer
from app.schemas.briefs import BriefView
from app.schemas.templates import GitflowRules, Matrix, SourcesRequest, Version
from app.services.templates import CatalogService
from app.services.templates.prompt import TemplatePrompt

router = APIRouter(prefix="/api", tags=["catalog"])
service = CatalogService()


@router.get("/version")
def version(request: Request) -> Version:
    """Versions, and readiness: `ready` is false while the database waits for a migration."""
    db = getattr(request.app.state, "db", None)
    behind = db.behind() if db is not None else False

    return Version(
        **service.version(),
        ready=not behind,
        database="behind" if behind else ("up to date" if db is not None else None),
    )


@router.get("/matrix")
def matrix() -> Matrix:
    return Matrix.model_validate(service.matrix())


@router.post("/matrix")
def matrix_with_sources(
    body: SourcesRequest,
) -> Matrix:
    return Matrix.model_validate(service.matrix(body.sources))


@router.get("/gitflow/rules")
def gitflow_rules() -> GitflowRules:
    return GitflowRules.model_validate(service.gitflow_rules())


@router.get(
    "/templates/prompt",
    response_model=BriefView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def template_prompt(
    request: Request,
    type: str = Query(max_length=255),
    template: str = Query(max_length=255),
    stack: str = Query("", max_length=255),
):
    """A self-contained Markdown brief that makes a coding agent create an app from one template and take its first release to a scope: text/markdown, or `{markdown}` when the caller accepts JSON."""
    markdown = TemplatePrompt(service).build(type, template, stack)

    return brief_answer(request, markdown, BriefView)

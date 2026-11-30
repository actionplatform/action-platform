"""Whether a release of an app can reach a stage: what the worker last checked, and a new check on request."""

from typing import Any

from fastapi import APIRouter, Query, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    ScopesDep,
    app_of,
    brief_answer,
    project_of,
)
from app.core.errors import Invalid
from app.modules.governance import FreezesService
from app.modules.governance.api import FreezesDep
from app.schemas import projects as schemas
from app.services.releases import ReadinessPrompt, ReadinessRequests
from app.services.scopes import ScopesService

router = APIRouter(prefix="/api/v1", tags=["management"])


def _marked(
    freezes: FreezesService,
    scopes: ScopesService,
    organization_id: str,
    app: Any,
    tag: str,
    rows: list[dict[str, Any]],
) -> list[schemas.ReadinessRow]:
    criticalities = {s.name: s.criticality for s in scopes.of(app)}

    return [
        schemas.ReadinessRow.model_validate(row)
        for row in freezes.marked(app, organization_id, tag, rows, criticalities)
    ]


@router.get("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/readiness")
def readiness(
    project_id: str,
    app_id: str,
    tag: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    freezes: FreezesDep,
    scopes_of: ScopesDep,
) -> list[schemas.ReadinessRow]:
    """What the worker last checked per stage, with the `scope.freeze` check of each stage a freeze holds now."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    rows = ReadinessRequests(request.app.state.db, queue).of(app, tag)

    return _marked(freezes, scopes_of, org.id, app, tag, rows)


@router.get(
    "/projects/{project_id}/apps/{app_id}/releases/{tag:path}/readiness/prompt",
    response_model=schemas.ReadinessPromptView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def readiness_prompt(
    project_id: str,
    app_id: str,
    tag: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    db: DbDep,
    stage: str | None = Query(None, max_length=255),
):
    """A self-contained Markdown brief a coding agent follows to unblock the release for a stage: its failed checks with the fix each reports, how to apply them and how to re-check: text/markdown, or `{markdown}` when the caller accepts JSON."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    rows = ReadinessRequests(request.app.state.db, queue).of(app, tag)
    markdown = ReadinessPrompt(db).build(project, app, tag, rows, stage)

    return brief_answer(request, markdown, schemas.ReadinessPromptView)


@router.post("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/readiness")
def check_readiness(
    project_id: str,
    app_id: str,
    tag: str,
    body: schemas.ReadinessRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    scopes_of: ScopesDep,
    freezes: FreezesDep,
) -> schemas.ReadinessQueued:
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)
    scopes = scopes_of.names(app)

    if body.stage and body.stage not in scopes:
        raise Invalid(
            f"no scope {body.stage!r} (scopes: {', '.join(scopes) or 'none'})"
        )

    if not scopes:
        raise Invalid("no scope, no readiness — create the app's scopes first")

    stages = (body.stage,) if body.stage else tuple(scopes)
    requests = ReadinessRequests(request.app.state.db, queue)
    release_id, release_tag = requests.release_of(app, tag)
    jobs = requests.request(
        org.id,
        app,
        release_id,
        release_tag,
        stages=stages,
        user_id=caller.user.id,
        strategy=body.strategy,
    )

    return schemas.ReadinessQueued(
        jobs=jobs,
        readiness=_marked(freezes, scopes_of, org.id, app, tag, requests.of(app, tag)),
    )

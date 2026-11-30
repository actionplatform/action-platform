"""The deploy targets of an app: where its releases go, which scopes each serves, who runs it."""

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    HELD,
    CallerDep,
    DbDep,
    DeployTargetsDep,
    HeldChangesDep,
    OrgDep,
    ProjectDirectoryDep,
    SnapshotDep,
    app_of,
    guarded,
    project_of,
    requester,
    waiting,
)
from app.api.dependencies.briefs import brief_answer
from app.api.dependencies.services import get_app_context
from app.schemas.deploy_targets import (
    DeployTargetList,
    DeployTargetRequest,
    RollbackPromptView,
)
from app.services.deployments.rollback_prompt import RollbackPrompt
from app.services.workspace.app_context import AppContext

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/deploy-targets"


@router.get(BASE)
def deploy_targets(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: DeployTargetsDep,
) -> DeployTargetList:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return DeployTargetList(**service.read(app, org.id))


@router.get(
    BASE + "/{name:path}/rollback-prompt",
    response_model=RollbackPromptView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def rollback_prompt(
    project_id: str,
    app_id: str,
    name: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    stage: str | None = Query(None, max_length=255),
    context: AppContext = Depends(get_app_context),
):
    """A self-contained Markdown brief a coding agent follows to roll one deploy target back in one scope: text/markdown, or `{markdown}` when the caller accepts JSON."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    markdown = RollbackPrompt(db, request.app.state.sealer, context).build(
        org.id, app, name, stage
    )

    return brief_answer(request, markdown, RollbackPromptView)


@router.post(BASE, status_code=201, responses=HELD, response_model=DeployTargetList)
def add_deploy_target(
    project_id: str,
    app_id: str,
    body: DeployTargetRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    snapshot: SnapshotDep,
    service: DeployTargetsDep,
    held: HeldChangesDep,
) -> DeployTargetList | JSONResponse:
    """Add a deploy target; 202 with `approval` when the project's policy holds app settings changes."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, None, body.stages))
    service.check(app, body, None)
    row = held.app_setting(
        org.id,
        app,
        "target.add",
        body.name or body.kind,
        body.model_dump(),
        requester(caller),
    )

    if row is not None:
        return waiting(row.id)

    service.add(app, body)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.put(BASE + "/{name:path}/overlay")
def apply_overlay(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    snapshot: SnapshotDep,
    service: DeployTargetsDep,
) -> DeployTargetList:
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name))
    service.apply_overlay(app, name)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.put(BASE + "/{name:path}", responses=HELD, response_model=DeployTargetList)
def update_deploy_target(
    project_id: str,
    app_id: str,
    name: str,
    body: DeployTargetRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    snapshot: SnapshotDep,
    service: DeployTargetsDep,
    held: HeldChangesDep,
) -> DeployTargetList | JSONResponse:
    """Change a deploy target; 202 with `approval` when the project's policy holds app settings changes."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name, body.stages))
    service.check(app, body, name)
    row = held.app_setting(
        org.id, app, "target.update", name, body.model_dump(), requester(caller)
    )

    if row is not None:
        return waiting(row.id)

    service.update(app, name, body)
    snapshot.take(app.registry_id)

    return DeployTargetList(**service.read(app, org.id))


@router.delete(BASE + "/{name:path}", status_code=204, responses=HELD)
def remove_deploy_target(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    snapshot: SnapshotDep,
    service: DeployTargetsDep,
    held: HeldChangesDep,
) -> Response:
    """Remove a deploy target; 202 with `approval` when the project's policy holds app settings changes."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name))
    row = held.app_setting(org.id, app, "target.remove", name, None, requester(caller))

    if row is not None:
        return waiting(row.id)

    service.remove(app, name)
    snapshot.take(app.registry_id)

    return Response(status_code=204)

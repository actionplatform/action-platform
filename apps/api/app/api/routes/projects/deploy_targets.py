"""The deploy targets of an app: where its releases go, which scopes each serves, who runs it."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    CallerDep,
    DbDep,
    DeployTargetsDep,
    NameMigrationsDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    SnapshotDep,
    app_of,
    guarded,
    project_of,
)
from app.api.dependencies.briefs import brief_answer
from app.api.dependencies.services import get_app_context
from app.core.errors import Conflict, Invalid
from app.modules.governance.api import HELD, HeldChangesDep, requester, waiting
from app.schemas.deploy_targets import (
    DeployTargetList,
    DeployTargetRequest,
    MigrateNameRequest,
    NameMoveView,
    RollbackPromptView,
)
from app.services.access.job_dispatcher import JobDispatcher
from app.services.deployments.rollback_prompt import RollbackPrompt
from app.services.workspace.app_context import AppContext

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/deploy-targets"
QUEUED: dict[int | str, dict[str, Any]] = {
    202: {"model": NameMoveView, "description": "the migration was queued"}
}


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


@router.post(BASE + "/{name:path}/migrate-name", responses=QUEUED)
def migrate_name(
    project_id: str,
    app_id: str,
    name: str,
    body: MigrateNameRequest,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    migrations: NameMigrationsDep,
) -> NameMoveView:
    """Migrate name of `scope`: for a scope whose AWS resources carry `ap-<org>-<project>-<app>`, every aws/lambda and aws/amplify target serving it gets its current release deployed under the app's own prefix, without the project, checked, and recorded as the URL the platform keeps for the target and scope; only then are the old resources deleted and the scope uses the new name from then on. Refused, with the reason, for a scope already on the new name, when the old resources own a custom domain, and when they hold data. `dry_run` (the default) answers the plan; `dry_run: false` queues the migration as a job (202), recorded as a deployment of each target and in the app's jobs. Needs app.release."""
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)
    move = migrations(app.registry_id).plan(app, org.slug, body.scope)

    if name not in [t.target for t in move.targets]:
        raise Invalid(f"{name} is not an AWS target serving {body.scope}")

    if body.dry_run:
        return NameMoveView(**asdict(move))

    job = JobDispatcher(queue).migrate_name(org, app, caller, body.scope)
    response.status_code = 202

    return NameMoveView(
        **{**asdict(move), "dry_run": False},
        job=job,
        status="queued",
        poll=f"/api/v1/jobs/{job}",
    )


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
    """Add a deploy target; 202 with `approval` when the project's policy holds app settings changes; 409 (`frozen`) when it would serve a scope a freeze holds now."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, None, body.stages))
    service.check(app, body, None)
    service.unfrozen(
        app,
        org.id,
        f"adding deploy target {body.name or body.kind}",
        None,
        body.stages,
    )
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
    held: HeldChangesDep,
) -> DeployTargetList:
    """Apply a target's overlay; 409 while the project's policy holds app settings changes, since it rewrites the stored target: change the target with `overlay: true`, which opens the request; 409 (`frozen`) while a freeze holds a scope it serves."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name))
    service.unfrozen(app, org.id, f"applying the overlay of {name}", name)

    if held.requests.holds(org.id, app.project_id, "app_settings"):
        raise Conflict(
            f"the approval policy holds changes to this app's deploy targets and the overlay rewrites {name}: change it with overlay on, which opens the request"
        )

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
    """Change a deploy target; 202 with `approval` when the project's policy holds app settings changes; 409 (`frozen`) when it serves, or would serve, a scope a freeze holds now."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name, body.stages))
    service.check(app, body, name)
    service.unfrozen(
        app,
        org.id,
        f"changing deploy target {name}",
        name,
        body.stages,
    )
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
    """Remove a deploy target; 202 with `approval` when the project's policy holds app settings changes; 409 (`frozen`) while a freeze holds a scope it serves."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)
    guarded(caller, project, service.guarded_scopes(app, name))
    service.unfrozen(app, org.id, f"removing deploy target {name}", name)
    row = held.app_setting(org.id, app, "target.remove", name, None, requester(caller))

    if row is not None:
        return waiting(row.id)

    service.remove(app, name)
    snapshot.take(app.registry_id)

    return Response(status_code=204)

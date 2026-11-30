"""Git-flow on the code host: what an app's host enforces, the per-app setting, applying it now, and the organization's default."""

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectDirectoryDep,
    ProtectionDep,
    QueueDep,
    allowed,
    app_of,
    permitted,
    project_of,
)
from app.modules.governance.api import HELD, HeldChangesDep, requester, waiting
from app.schemas import protection as schemas
from app.services.jobs.kinds import Kind
from app.services.protection.sweep import reconcile_payload

router = APIRouter(prefix="/api/v1", tags=["management"])


def _actor(caller: CallerDep) -> str:
    return caller.user.name or caller.user.email


def _queue_apply(queue: QueueDep, org_id: str, app: Any, actor: str) -> str:
    return queue.enqueue(
        Kind.PROTECTION,
        {**reconcile_payload(org_id, app.id, app.registry_id, "apply"), "actor": actor},
        organization_id=org_id,
        app_id=app.id,
        dedupe_key="apply",
    ).id


@router.get("/projects/{project_id}/apps/{app_id}/protection")
def protection_status(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    protection: ProtectionDep,
    refresh: bool = False,
) -> schemas.Protection:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    if refresh:
        protection.check(org.id, app)

    return schemas.Protection(**protection.view(org.id, app))


@router.put(
    "/projects/{project_id}/apps/{app_id}/protection",
    responses=HELD,
    response_model=schemas.Protection,
)
def set_protection(
    project_id: str,
    app_id: str,
    body: schemas.ProtectionRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    protection: ProtectionDep,
    queue: QueueDep,
    db: DbDep,
    held: HeldChangesDep,
) -> schemas.Protection | JSONResponse:
    """Whether the code host enforces git-flow on the app; 202 with `approval` when the project's policy holds app settings changes."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)

    if protection.weakens(org.id, app, body.enforce):
        permitted(caller, project, "project.manage")

    row = held.app_setting(
        org.id, app, "protection.set", None, body.enforce, requester(caller)
    )

    if row is not None:
        return waiting(row.id)

    view = protection.set_enforce(org.id, app, body.enforce, _actor(caller))
    db.commit()
    job_id = (
        _queue_apply(queue, org.id, app, _actor(caller)) if view["enforce"] else None
    )

    return schemas.Protection(**view, job_id=job_id)


@router.post("/projects/{project_id}/apps/{app_id}/protection/apply", status_code=202)
def apply_protection(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    protection: ProtectionDep,
    queue: QueueDep,
) -> schemas.Protection:
    project = project_of(writes, caller, org, project_id, "app.configure")
    app = app_of(writes, caller, project, app_id)

    job_id = _queue_apply(queue, org.id, app, _actor(caller))

    return schemas.Protection(**protection.view(org.id, app), job_id=job_id)


@router.get("/settings/protection")
def protection_default(
    org: OrgDep, caller: CallerDep, protection: ProtectionDep
) -> schemas.ProtectionDefault:
    return schemas.ProtectionDefault(enforce=protection.organization_default(org.id))


@router.put("/settings/protection")
def set_protection_default(
    body: schemas.ProtectionDefault,
    org: OrgDep,
    caller: CallerDep,
    protection: ProtectionDep,
    queue: QueueDep,
    db: DbDep,
) -> schemas.ProtectionDefault:
    allowed(caller, org, "org.manage")
    protection.set_default(org.id, body.enforce, caller.user.id)
    db.commit()

    if body.enforce:
        queue.enqueue(Kind.PROTECTION_SWEEP, {})

    return schemas.ProtectionDefault(enforce=body.enforce)

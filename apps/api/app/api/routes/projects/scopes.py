"""The scopes of an app: where its releases are deployed, each with a kind and a criticality."""

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    ScopesDep,
    app_of,
    permitted,
    project_of,
)
from app.modules.governance.api import (
    HELD,
    FreezesDep,
    HeldChangesDep,
    requester,
    waiting,
)
from app.schemas import projects as schemas
from app.services.access.job_dispatcher import JobDispatcher
from app.services.scopes import ScopesService

router = APIRouter(prefix="/api/v1", tags=["management"])


def _page(service: ScopesService, app) -> schemas.Scopes:
    return schemas.Scopes(
        items=[
            schemas.ScopeRow.model_validate(s, from_attributes=True)
            for s in service.of(app)
        ],
        default_kind=service.default_kind(app),
        **ScopesService.vocabulary(),
    )


@router.get("/projects/{project_id}/apps/{app_id}/scopes")
def scopes(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
) -> schemas.Scopes:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return _page(service, app)


@router.get("/projects/{project_id}/apps/{app_id}/scopes/health")
def scopes_health(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
) -> schemas.ScopeHealthPage:
    """The latest health of each scope of the app; `unknown` for a scope without a health check or a result yet. Readable by whoever reads the scopes."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return schemas.ScopeHealthPage(items=service.health(app))


@router.put("/projects/{project_id}/apps/{app_id}/scopes/{name}/health-check")
def set_scope_health_check(
    project_id: str,
    app_id: str,
    name: str,
    body: schemas.ScopeHealthRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
) -> schemas.ScopeHealthPage:
    """Declare the http(s) URL the platform probes every few minutes to say whether the scope is healthy, or clear it with a null `url`. Needs project.manage."""
    project = project_of(writes, caller, org, project_id, "project.manage")
    app = app_of(writes, caller, project, app_id)
    service.set_health_check(app, name, body.url)

    return schemas.ScopeHealthPage(items=service.health(app))


@router.post(
    "/projects/{project_id}/apps/{app_id}/scopes",
    status_code=201,
    responses=HELD,
    response_model=schemas.Scopes,
)
def create_scope(
    project_id: str,
    app_id: str,
    body: schemas.ScopeRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
    held: HeldChangesDep,
) -> schemas.Scopes | JSONResponse:
    """Add a scope; 202 with `approval` when the project's policy holds app settings changes."""
    project = project_of(writes, caller, org, project_id, "project.manage")
    app = app_of(writes, caller, project, app_id)
    service.check(app, body.model_dump())
    row = held.app_setting(
        org.id, app, "scope.create", body.name, body.model_dump(), requester(caller)
    )

    if row is not None:
        return waiting(row.id)

    service.create(app, body.model_dump(), caller.user.id)

    return _page(service, app)


@router.put(
    "/projects/{project_id}/apps/{app_id}/scopes/{name}",
    responses=HELD,
    response_model=schemas.Scopes,
)
def update_scope(
    project_id: str,
    app_id: str,
    name: str,
    body: schemas.ScopeRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
    held: HeldChangesDep,
    freezes: FreezesDep,
) -> schemas.Scopes | JSONResponse:
    """Change a scope; 202 with `approval` when the project's policy holds app settings changes; 409 (`frozen`) when it would take a scope out of a freeze on now."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    permitted(caller, project, service.update_permission(app, name, body.model_dump()))
    service.check(app, body.model_dump(), name)
    freezes.keeps(
        app,
        org.id,
        name,
        service.get(app, name).criticality,
        body.model_dump().get("criticality") or "low",
    )
    row = held.app_setting(
        org.id,
        app,
        "scope.update",
        name,
        {**body.model_dump(), "name": name},
        requester(caller),
    )

    if row is not None:
        return waiting(row.id)

    service.update(app, name, body.model_dump())

    return _page(service, app)


@router.delete(
    "/projects/{project_id}/apps/{app_id}/scopes/{name}",
    status_code=204,
    responses=HELD,
)
def delete_scope(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
    queue: QueueDep,
    held: HeldChangesDep,
    freezes: FreezesDep,
) -> Response:
    """Remove a scope; 202 with `approval` when the project's policy holds app settings changes; 409 (`frozen`) while a freeze holds it."""
    project = project_of(writes, caller, org, project_id, "project.manage")
    app = app_of(writes, caller, project, app_id)
    freezes.keeps(app, org.id, name, service.get(app, name).criticality, None)
    row = held.app_setting(org.id, app, "scope.delete", name, None, requester(caller))

    if row is not None:
        return waiting(row.id)

    service.delete(
        app,
        name,
        live=queue.live_deploy(app.id, name) is not None
        or queue.held_rollout(app.id, name) is not None,
    )

    return Response(status_code=204)


@router.post(
    "/projects/{project_id}/apps/{app_id}/scopes/{name}/destroy",
    status_code=202,
    response_model=schemas.ScopeDestroyQueued,
)
def destroy_scope(
    project_id: str,
    app_id: str,
    name: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ScopesDep,
    queue: QueueDep,
    freezes: FreezesDep,
    body: schemas.ScopeDestroyRequest | None = None,
) -> schemas.ScopeDestroyQueued:
    """Tear down what the scope runs — every deploy target serving it, or `target` — as a job on the worker (202), recorded with who asked; the scope stays. Needs project.manage and app.release, as Delete stacks does; 409 (`frozen`) while a freeze holds the scope, 409 while a deploy to it runs or holds it."""
    project = project_of(writes, caller, org, project_id, "project.manage")
    permitted(caller, project, "app.release")
    app = app_of(writes, caller, project, app_id)
    freezes.keeps_up(app, org.id, name, service.get(app, name).criticality)
    job = JobDispatcher(queue).destroy_scope(
        org, app, caller, name, body.target if body else None
    )

    return schemas.ScopeDestroyQueued(
        job=job, status="queued", poll=f"/api/v1/jobs/{job}"
    )

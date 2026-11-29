"""Change runs of an app: commit what it has pending — a deploy overlay or any other pending change — automatically up to the merge (and a release and a deploy when asked), or step by step."""

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrganizationRepoDep,
    OrgDep,
    ProjectsRepoDep,
    QueueDep,
    allowed,
    app_of,
    permitted,
    project_of,
)
from app.api.dependencies.services import get_config_store
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.schemas import change_runs as schemas
from app.services.configuration.change_flow import AUTOMATIC
from app.services.configuration.change_runs import ChangeRunService, run_view
from app.services.deploy_targets import DeployTargetsService

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/change-runs"


def _service(
    request: Request,
    db: DbDep,
    queue: QueueDep,
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> ChangeRunService:
    return ChangeRunService(
        db, request.app.state.db, request.app.state.sealer, registry, queue, configs
    )


ServiceDep = Depends(_service)


@router.post(BASE, status_code=202)
def start_change_run(
    project_id: str,
    app_id: str,
    body: schemas.ChangeRunRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
    service: ChangeRunService = ServiceDep,
) -> schemas.ChangeRunView:
    """Commit the app's pending changes as a run: with `overlay` (a deploy target's name) its overlay is applied first, and platform.toml is exported when the repository's copy differs. The run opens an issue, commits on `chore/<issue>-<slug>` from the git-flow base through the code host's API, audits git-flow and opens the pull request. `mode` (default: the organization's, Settings › Git rules) `manual` stops there; `automatic` waits on the pull request's CI and merges it through the same gates as merge_pull_request, then with `release` cuts a patch release from the base and with `scope` deploys it there once readiness passes. A gate that refuses stops the run with the reason and leaves the pull request open. Needs app.configure and app.flow; automatic and release need app.release. While a run of the app has not ended, a start answers it."""
    project = project_of(writes, caller, org, project_id, "app.configure")
    permitted(caller, project, "app.flow")
    app = app_of(writes, caller, project, app_id)
    mode = service.mode_of(org.id, body.mode)

    if mode == AUTOMATIC or body.release:
        permitted(caller, project, "app.release")

    active = service.check(app, mode, body.release, body.scope)

    if active is not None:
        return schemas.ChangeRunView(**run_view(active))

    overlay = None

    if body.overlay:
        overlay = DeployTargetsService(registry, configs, db).apply_overlay(
            app, body.overlay
        )

    row = service.start(
        org.id, app, caller.user.id, mode, overlay, body.release, body.scope
    )

    return schemas.ChangeRunView(**run_view(row))


@router.get(BASE)
def change_runs(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    limit: int = Query(5, ge=1, le=50),
    service: ChangeRunService = ServiceDep,
) -> schemas.ChangeRunList:
    """The app's latest change runs, newest first, and the mode a start takes when it names none."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return schemas.ChangeRunList(
        default_mode=service.default_mode(org.id),
        items=[
            schemas.ChangeRunView(**run_view(r)) for r in service.recent(app, limit)
        ],
    )


@router.get(BASE + "/{run_id}")
def change_run(
    project_id: str,
    app_id: str,
    run_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    service: ChangeRunService = ServiceDep,
) -> schemas.ChangeRunView:
    """How a run stands: its status, the step it reached, the issue and pull request it opened, the release and deploy it started, and why it stopped."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return schemas.ChangeRunView(**run_view(service.get(app, run_id)))


@router.post(BASE + "/{run_id}/merge")
def merge_change_run(
    project_id: str,
    app_id: str,
    run_id: str,
    body: schemas.ChangeMergeRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    service: ChangeRunService = ServiceDep,
) -> schemas.ChangeMerge:
    """The merge plan of the pull request a manual run opened, or an automatic one left open when a gate stopped it; without `dry_run`, the merge through the same gates as merge_pull_request (CI green, reviews, not a draft, git-flow), which ends the run. Needs app.release."""
    app = app_of(
        writes,
        caller,
        project_of(writes, caller, org, project_id, "app.release"),
        app_id,
    )
    plan = service.merge(app, run_id, body.dry_run)

    return schemas.ChangeMerge(
        plan=plan, run=schemas.ChangeRunView(**run_view(service.get(app, run_id)))
    )


@router.get("/settings/change-flow")
def change_flow(
    org: OrgDep, service: ChangeRunService = ServiceDep
) -> schemas.ChangeFlowSetting:
    """The mode a change run takes when its start names none."""
    return schemas.ChangeFlowSetting(mode=service.default_mode(org.id))


@router.put("/settings/change-flow")
def set_change_flow(
    body: schemas.ChangeFlowSetting,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationRepoDep,
) -> schemas.ChangeFlowSetting:
    """Set the organization's default mode for change runs. Needs org.manage."""
    allowed(caller, org, "org.manage")

    return schemas.ChangeFlowSetting(mode=writes.set_change_flow(org.id, body.mode))

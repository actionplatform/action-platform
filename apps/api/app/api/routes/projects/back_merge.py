"""Back-merge for one app: the pull request that brings the stable branch back into develop, and Sync develop, which opens it on demand."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from action_platform.core.exception import ActionPlatformError
from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectsRepoDep,
    QueueDep,
    app_of,
    project_of,
)
from app.core.errors import Invalid
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.schemas import back_merge as schemas
from app.services.activity.back_merge import BackMergeService

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}"


def _service(request: Request, queue, registry: Registry) -> BackMergeService:
    return BackMergeService(
        request.app.state.db, request.app.state.sealer, registry, queue
    )


@router.get(BASE + "/back-merge")
def back_merge(
    project_id: str,
    app_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    queue: QueueDep,
    registry: Registry = Depends(get_registry),
) -> schemas.BackMergeState:
    """The app's latest back-merge: waiting on CI, pending with the reason it stays open, merged or closed; null when there was none."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return schemas.BackMergeState(
        back_merge=_service(request, queue, registry).current(app.id)
    )


@router.post(BASE + "/sync-develop", response_model=schemas.SyncDevelopPreview)
def sync_develop(
    project_id: str,
    app_id: str,
    body: schemas.SyncDevelopRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    queue: QueueDep,
    registry: Registry = Depends(get_registry),
):
    """Bring the stable branch back into develop. A dry run (the default) answers what the host's compare shows on main/master and not on develop and the branch it would open; otherwise a `back_merge` job opens `chore/sync-<main>-<sha>` and the pull request into develop, merged by the platform in auto mode once its gates pass (202 with the job)."""
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)
    service = _service(request, queue, registry)

    try:
        preview = service.preview(app.id)
    except ActionPlatformError as e:
        raise Invalid(str(e)) from e

    if body.dry_run:
        return schemas.SyncDevelopPreview(dry_run=True, **preview)

    if not preview["develop"] or not preview["stable"]:
        raise Invalid("the repository has no develop branch to sync")

    job = service.enqueue(org.id, app.id, "", "sync develop", caller.user.id)

    return JSONResponse(
        status_code=202,
        content=schemas.SyncDevelopPreview(
            dry_run=False, job=job, poll=f"/api/v1/jobs/{job}", **preview
        ).model_dump(mode="json"),
    )

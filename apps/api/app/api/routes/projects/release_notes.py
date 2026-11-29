"""AI release notes of an app's release: written into its host release from a finished release_notes run."""

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectsRepoDep,
    allowed,
    app_of,
    project_of,
)
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.schemas import releases as schemas
from app.services.releases import ReleaseNotesService

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/notes")
def apply_release_notes(
    project_id: str,
    app_id: str,
    tag: str,
    body: schemas.ReleaseNotesApply,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    registry: Registry = Depends(get_registry),
) -> schemas.ReleaseNotesApplied:
    """The body the notes of a finished `release_notes` AI job (its `result_id`) give the tag's release on the code host, the conventional changelog kept below them; `dry_run: false` writes it (needs app.release; audited in the app's jobs). Start that job with `POST .../ai/release_notes` and `params.tag`, and read its `result_id` from `GET .../ai/jobs/{job_id}`; every bullet is checked again against the release's commits, pull requests and issues before it is written."""
    allowed(caller, org, "app.release", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    state = request.app.state

    return schemas.ReleaseNotesApplied(
        **ReleaseNotesService(state.db, state.sealer, registry).apply(
            org, app, caller, tag, body.result_id, body.dry_run
        )
    )

"""AI release notes of an app's release: written into its host release from a finished release_notes run."""

from fastapi import APIRouter

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    ReleaseNotesDep,
    app_of,
    project_of,
)
from app.schemas import releases as schemas

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/notes")
def apply_release_notes(
    project_id: str,
    app_id: str,
    tag: str,
    body: schemas.ReleaseNotesApply,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    notes: ReleaseNotesDep,
) -> schemas.ReleaseNotesApplied:
    """The body the notes of a finished `release_notes` AI job (its `result_id`) give the tag's release on the code host, the conventional changelog kept below them; `dry_run: false` writes it (needs app.release; audited in the app's jobs). Start that job with `POST .../ai/release_notes` and `params.tag`, and read its `result_id` from `GET .../ai/jobs/{job_id}`; every bullet is checked again against the release's commits, pull requests and issues before it is written."""
    project = project_of(writes, caller, org, project_id, "app.release")
    app = app_of(writes, caller, project, app_id)

    return schemas.ReleaseNotesApplied(
        **notes.apply(org, app, caller, tag, body.result_id, body.dry_run)
    )

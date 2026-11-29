"""Fix with AI for one app: start a run on the organization's model, follow it, read its transcript, cancel it."""

from fastapi import APIRouter

from app.api.dependencies import (
    AiFixDep,
    CallerDep,
    DbDep,
    OrgDep,
    PipelinesDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.schemas import ai_fix as schemas
from app.services.ai_fix import (
    cancel_run,
    run_of,
    run_view,
    transcript_of,
)

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/ai-fix"


@router.post(BASE, status_code=202)
def start_ai_fix(
    project_id: str,
    app_id: str,
    body: schemas.AiFixRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    fixer: AiFixDep,
    pipelines: PipelinesDep,
) -> schemas.AiFixQueued:
    """An `ai_fix` run on the organization's model from the security or CI brief. In `ci` mode (Settings › AI) the agent only reads and writes files through the code host; the platform opens an issue and a draft pull request and the app's CI tests it. In `sandbox` mode it runs the app's commands in a sandbox and the platform opens the pull request only when the app's tests pass. With `pull_request` (a security fix, CI mode) the run commits on the branch of that open fix pull request of the app instead of opening an issue, a branch and a pull request, and waits on that pull request's CI; a relock the pull request already holds is then not refused. A second start of the same target answers the run that has not ended."""
    project = project_of(writes, caller, org, project_id, "app.flow")
    app = app_of(writes, caller, project, app_id)
    row = fixer.start(db, pipelines, org, project, app, body, caller.user.id)

    return schemas.AiFixQueued(job_id=row.job_id, mode=row.mode, status=row.status)


@router.get(BASE + "/{job_id}")
def ai_fix_run(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.AiFixRunView:
    """How a run stands or ended: its steps, the issue and pull request it opened, its attempts in CI mode, or why it opened none."""
    app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return schemas.AiFixRunView(**run_view(run_of(db, app_id, job_id)))


@router.get(BASE + "/{job_id}/transcript")
def ai_fix_transcript(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.AiFixTranscript:
    """Every turn of the model and every tool call of the run, secrets masked, as kept for audit."""
    app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)
    row = run_of(db, app_id, job_id)

    return schemas.AiFixTranscript(job_id=row.job_id, entries=transcript_of(row))


@router.post(BASE + "/{job_id}/cancel")
def cancel_ai_fix(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.AiFixRunView:
    """Stop the run before the model's next turn, discarding what it changed; a run waiting on CI ends at once and its pull request stays a draft."""
    app_of(
        writes, caller, project_of(writes, caller, org, project_id, "app.flow"), app_id
    )

    return schemas.AiFixRunView(**run_view(cancel_run(db, app_id, job_id)))

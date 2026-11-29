"""Fix with AI for one app: start a run on the organization's model, follow it, read its transcript, cancel it."""

from fastapi import APIRouter, HTTPException, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    PipelinesDep,
    ProjectsRepoDep,
    QueueDep,
    allowed,
    app_of,
    project_of,
)
from app.schemas import ai_fix as schemas
from app.services.ai_fix import (
    cancel_run,
    check_available,
    queue_ai_fix,
    run_of,
    run_view,
    transcript_of,
)
from app.services.ci.prompt import CiFixPrompt
from app.services.security import FixPrompt

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}/ai-fix"


@router.post(BASE, status_code=202)
def start_ai_fix(
    project_id: str,
    app_id: str,
    body: schemas.AiFixRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
    queue: QueueDep,
    pipelines: PipelinesDep,
) -> schemas.AiFixQueued:
    """An `ai_fix` job: the organization's model fixes the app in a sandbox from the security or CI brief; the platform opens a pull request only when the app's tests pass. Follow it with the job's logs."""
    allowed(caller, org, "app.flow", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    check_available(db, request.app.state.sealer, org.id, request.app.state.db)
    ref = ""

    if body.kind == "ci_fix_ai":
        if body.run is None:
            raise HTTPException(422, "a CI fix names the failed run")

        brief = CiFixPrompt(pipelines).build(org.id, app, body.job, body.run)
        ref = pipelines.run(org.id, app, body.job, body.run).run.branch or ""
    else:
        brief = FixPrompt(db).build(project, [app], app_id=app.id)

    job_id = queue_ai_fix(
        queue,
        db,
        org.id,
        app,
        body.kind,
        brief,
        user_id=caller.user.id,
        run=body.run,
        ci_job=body.job,
        ref=ref,
    )

    return schemas.AiFixQueued(job_id=job_id)


@router.get(BASE + "/{job_id}")
def ai_fix_run(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.AiFixRunView:
    """How a run stands or ended: the pull request it opened, or why it opened none."""
    app_of(writes, caller, project_of(writes, org, project_id), app_id)

    return schemas.AiFixRunView(**run_view(run_of(db, app_id, job_id)))


@router.get(BASE + "/{job_id}/transcript")
def ai_fix_transcript(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.AiFixTranscript:
    """Every turn of the model and every tool call of the run, secrets masked, as kept for audit."""
    app_of(writes, caller, project_of(writes, org, project_id), app_id)
    row = run_of(db, app_id, job_id)

    return schemas.AiFixTranscript(job_id=row.job_id, entries=transcript_of(row))


@router.post(BASE + "/{job_id}/cancel")
def cancel_ai_fix(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.AiFixRunView:
    """Stop the run before the model's next turn; what it changed is discarded and no pull request is opened."""
    allowed(caller, org, "app.flow", whole_org=False)
    app_of(writes, caller, project_of(writes, org, project_id), app_id)

    return schemas.AiFixRunView(**run_view(cancel_run(db, app_id, job_id)))

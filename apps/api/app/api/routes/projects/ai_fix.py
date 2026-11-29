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
from app.core.errors import Conflict
from app.schemas import ai_fix as schemas
from app.services.ai_fix import (
    cancel_run,
    check_available,
    fix_pull_request,
    pull_request_brief,
    queue_ai_fix,
    refuse_relock,
    run_of,
    run_view,
    sandbox_of,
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
    """An `ai_fix` run on the organization's model from the security or CI brief. In `ci` mode (Settings › AI) the agent only reads and writes files through the code host; the platform opens an issue and a draft pull request and the app's CI tests it. In `sandbox` mode it runs the app's commands in a sandbox and the platform opens the pull request only when the app's tests pass. With `pull_request` (a security fix, CI mode) the run commits on the branch of that open fix pull request of the app instead of opening an issue, a branch and a pull request, and waits on that pull request's CI; a relock the pull request already holds is then not refused. A second start of the same target answers the run that has not ended."""
    allowed(caller, org, "app.flow", whole_org=False)
    project = project_of(writes, org, project_id)
    app = app_of(writes, caller, project, app_id)
    mode = check_available(db, request.app.state.sealer, org.id, request.app.state.db)
    ref = ""
    pr = None

    if body.pull_request is not None:
        if body.kind != "security_fix_ai":
            raise HTTPException(422, "only a security fix runs on a pull request")

        if mode != "ci":
            raise Conflict(
                "Fix with AI on an existing pull request commits through the code host's API, which is CI mode: in sandbox mode it opens its own pull request (Settings › AI picks the mode)"
            )

        pr = fix_pull_request(db, app, body.pull_request)
    elif mode == "ci" and body.kind == "security_fix_ai":
        refuse_relock(db, app, sandbox_of(request.app.state.db).ready)

    if body.kind == "ci_fix_ai":
        if body.run is None:
            raise HTTPException(422, "a CI fix names the failed run")

        brief = CiFixPrompt(pipelines).build(org.id, app, body.job, body.run)
        ref = pipelines.run(org.id, app, body.job, body.run).run.branch or ""
    else:
        brief = FixPrompt(db).build(project, [app], app_id=app.id)

        if pr is not None:
            brief = pull_request_brief(brief, pr)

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
        mode=mode,
        pull_request=body.pull_request,
    )
    row = run_of(db, app.id, job_id)

    return schemas.AiFixQueued(job_id=job_id, mode=row.mode, status=row.status)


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
    """How a run stands or ended: its steps, the issue and pull request it opened, its attempts in CI mode, or why it opened none."""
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
    """Stop the run before the model's next turn, discarding what it changed; a run waiting on CI ends at once and its pull request stays a draft."""
    allowed(caller, org, "app.flow", whole_org=False)
    app_of(writes, caller, project_of(writes, org, project_id), app_id)

    return schemas.AiFixRunView(**run_view(cancel_run(db, app_id, job_id)))

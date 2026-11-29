"""AI: the organization's settings (opt-in, provider, model, the write-only key, the monthly token limit) and the AI tasks an app runs."""

import json

from fastapi import APIRouter, HTTPException, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectsRepoDep,
    QueueDep,
    allowed,
    app_of,
    project_of,
)
from app.repositories.ai import AiStore
from app.schemas import ai as schemas
from app.services.ai import (
    AiSettingsService,
    AiTasks,
    payload_of,
    task_spec,
)
from app.services.ai_fix import sandbox_of
from app.services.jobs.kinds import Kind

router = APIRouter(prefix="/api/v1", tags=["management"])


def _service(request: Request, db: DbDep) -> AiSettingsService:
    return AiSettingsService(AiStore(db, request.app.state.sealer))


def _view(request: Request, data: dict) -> schemas.AiSettingsView:
    return schemas.AiSettingsView(
        **data, sandbox=sandbox_of(request.app.state.db).as_dict()
    )


def _actor(caller: CallerDep) -> str:
    return caller.user.name or caller.user.email


@router.get("/settings/ai")
def ai_settings(
    request: Request, org: OrgDep, caller: CallerDep, db: DbDep
) -> schemas.AiSettingsView:
    """Every member reads whether AI is on and which model answers; the key never leaves the platform."""
    return _view(request, _service(request, db).view(org.id))


@router.put("/settings/ai")
def set_ai_settings(
    body: schemas.AiSettingsUpdate,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
) -> schemas.AiSettingsView:
    """Opt in or out, pick the provider, the model and the Fix with AI mode (`ci`, or `sandbox` only while a worker's sandbox is ready; omitted keeps it), set the monthly token limit; `api_key` replaces the stored key when given."""
    allowed(caller, org, "org.manage")
    sandbox = sandbox_of(request.app.state.db)
    view = _service(request, db).update(
        org.id, _actor(caller), body, None if sandbox.ready else sandbox.reason
    )
    db.commit()

    return _view(request, view)


@router.delete("/settings/ai/key")
def remove_ai_key(
    request: Request, org: OrgDep, caller: CallerDep, db: DbDep
) -> schemas.AiSettingsView:
    """Forget the key; AI turns off until a new one is set."""
    allowed(caller, org, "org.manage")
    view = _service(request, db).remove_key(org.id, _actor(caller))
    db.commit()

    return _view(request, view)


@router.post("/projects/{project_id}/apps/{app_id}/ai/{task}", status_code=202)
def start_ai_task(
    project_id: str,
    app_id: str,
    task: str,
    body: schemas.AiTaskRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    queue: QueueDep,
) -> schemas.AiTaskStarted:
    """Start an AI task on the app; the answer is a proposal read with the job id, never applied."""
    spec = task_spec(task)
    project = project_of(writes, caller, org, project_id, spec.permission)
    app = app_of(writes, caller, project, app_id)
    state = request.app.state

    if not AiTasks(state.db, state.sealer, None).available(org.id):
        raise HTTPException(
            409, "AI is off for this organization: an admin turns it on in Settings, AI"
        )

    job = queue.enqueue(
        Kind.AI_TASK,
        payload_of(org.id, app, spec.name, body.params, caller.user.id),
        organization_id=org.id,
        app_id=app.id,
        dedupe_key=f"{spec.name}:{json.dumps(body.params, sort_keys=True)}"[:255],
    )

    return schemas.AiTaskStarted(job_id=job.id, task=spec.name)


@router.get("/projects/{project_id}/apps/{app_id}/ai/jobs/{job_id}")
def ai_task_job(
    project_id: str,
    app_id: str,
    job_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    queue: QueueDep,
) -> schemas.AiTaskJob:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    job = queue.get(job_id)

    if (
        job is None
        or job.kind != Kind.AI_TASK
        or job.app_id != app.id
        or job.organization_id != org.id
    ):
        raise HTTPException(404, "no such AI job on this app")

    payload = json.loads(job.payload or "{}")
    result = json.loads(job.result) if job.result and job.status == "done" else None

    return schemas.AiTaskJob(
        job_id=job.id,
        task=payload.get("task") or "",
        status=job.status,
        error=job.error,
        result=schemas.AiTaskOutcome(**result) if result else None,
    )

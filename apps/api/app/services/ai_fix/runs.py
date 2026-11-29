"""Starting, reading and cancelling Fix with AI runs: the gate (AI on, budget left), the job, and the run's view."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AiFixRun, App
from app.core.errors import Conflict, NotFound
from app.repositories.ai import AiStore
from app.repositories.ai_fix import AiFixRuns, transcript_of
from app.services.ai.factory import ProviderFactory
from app.services.ai_fix.health import SandboxHealth, sandbox_status
from app.services.jobs.queue import USER
from app.services.jobs.workers import Workers

JOB = "ai_fix"


def sandbox_of(database: Any) -> SandboxHealth:
    """The Fix with AI sandbox as the live workers report it."""
    return sandbox_status(Workers(database).sandbox_reports())


def check_available(
    db: DbSession, sealer: Any, organization_id: str, database: Any = None
) -> None:
    """Refuse when the organization has not opted in, has no key, spent its monthly tokens, or no worker's sandbox is ready."""
    factory = ProviderFactory(AiStore(db, sealer))

    if factory.for_organization(organization_id) is None:
        raise Conflict(
            "the organization has not enabled AI: an admin turns it on under Settings › AI"
        )

    factory.check_budget(organization_id)

    if database is not None:
        sandbox = sandbox_of(database)

        if not sandbox.ready:
            raise Conflict(f"Fix with AI cannot run now: {sandbox.reason}")


def queue_ai_fix(
    queue: Any,
    db: DbSession,
    organization_id: str,
    app: App,
    kind: str,
    brief: str,
    user_id: str | None = None,
    run: int | None = None,
    ci_job: str = "",
    ref: str = "",
) -> str:
    """One live run per app and kind: a second start joins the job already queued or running."""
    payload = {
        "path": f"projects/{app.project_id}/apps/{app.id}/ai-fix",
        "method": "POST",
        "body": {"kind": kind, "run": run, "job": ci_job},
        "registry_id": app.registry_id,
        "organization_id": organization_id,
        "project_id": app.project_id,
        "app_id": app.id,
        "user_id": user_id,
        "kind": kind,
        "brief": brief,
        "run": run,
        "ref": ref,
    }
    job = queue.enqueue(
        JOB,
        payload,
        organization_id=organization_id,
        app_id=app.id,
        dedupe_key=kind,
        priority=USER,
    )
    AiFixRuns(db).queued(job.id, payload)
    db.commit()

    return job.id


def run_of(db: DbSession, app_id: str, job_id: str) -> AiFixRun:
    row = AiFixRuns(db).get(job_id)

    if row is None or row.app_id != app_id:
        raise NotFound("run not found")

    return row


def cancel_run(db: DbSession, app_id: str, job_id: str) -> AiFixRun:
    run_of(db, app_id, job_id)
    row = AiFixRuns(db).cancel(job_id)
    db.commit()

    return row


def run_view(row: AiFixRun) -> dict[str, Any]:
    return {
        "job_id": row.job_id,
        "app_id": row.app_id,
        "kind": row.kind,
        "status": row.status,
        "cancel_requested": row.cancel_requested,
        "base": row.base or None,
        "branch": row.branch or None,
        "isolation": row.isolation or None,
        "summary": row.summary,
        "reason": row.reason,
        "tests": row.tests,
        "provider": row.provider or None,
        "model": row.model or None,
        "steps": row.steps,
        "usage": {
            "input_tokens": row.input_tokens,
            "output_tokens": row.output_tokens,
        },
        "pull_request": (
            {"number": row.pr_number, "url": row.pr_url}
            if row.pr_number and row.pr_url
            else None
        ),
        "created_at": row.created_at,
        "finished_at": row.finished_at,
    }


__all__ = [
    "JOB",
    "cancel_run",
    "check_available",
    "sandbox_of",
    "queue_ai_fix",
    "run_of",
    "run_view",
    "transcript_of",
]

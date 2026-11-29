"""Starting, reading and cancelling Fix with AI runs: the gate (AI on, budget left, the mode's own needs), one active run per app and target, and the run's view."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AcceptedRisk, AiFixRun, App, VulnerabilityFinding
from app.core.errors import Conflict, NotFound
from app.core.shared.clock import now
from app.repositories.ai import AiStore
from app.repositories.ai_fix import AiFixRuns, events_of, transcript_of
from app.services.ai import CI, SANDBOX, ProviderFactory, mode_of
from app.services.ai_fix.health import SandboxHealth, sandbox_status
from app.services.jobs.queue import USER
from app.services.jobs.workers import Workers

JOB = "ai_fix"
MAX_ATTEMPTS = 3
SECURITY_TARGET = "security"


def sandbox_of(database: Any) -> SandboxHealth:
    """The Fix with AI sandbox as the live workers report it."""
    return sandbox_status(Workers(database).sandbox_reports())


def check_available(
    db: DbSession, sealer: Any, organization_id: str, database: Any = None
) -> str:
    """The mode a run takes. Refused when the organization has not opted in, has no key or spent its monthly tokens; sandbox mode also while no worker's sandbox is ready."""
    factory = ProviderFactory(AiStore(db, sealer))

    if factory.for_organization(organization_id) is None:
        raise Conflict(
            "the organization has not enabled AI: an admin turns it on under Settings › AI"
        )

    factory.check_budget(organization_id)
    mode = mode_of(AiStore(db, sealer).of(organization_id))

    if mode == SANDBOX and database is not None:
        sandbox = sandbox_of(database)

        if not sandbox.ready:
            raise Conflict(
                f"Fix with AI cannot run now in sandbox mode: {sandbox.reason}. CI mode needs no sandbox: an admin picks it under Settings › AI"
            )

    return mode


def needs_relock(db: DbSession, app: App) -> list[VulnerabilityFinding]:
    """The open findings of the app's default branch on a transitive dependency: fixing one regenerates a lockfile, which CI mode cannot do."""
    at = now()
    risks = [
        r
        for r in db.scalars(
            select(AcceptedRisk).where(AcceptedRisk.project_id == app.project_id)
        )
        if r.until is None or r.until.date() >= at.date()
    ]

    return [
        f
        for f in db.scalars(
            select(VulnerabilityFinding).where(
                VulnerabilityFinding.app_id == app.id,
                VulnerabilityFinding.ref_kind == "branch",
                VulnerabilityFinding.fixed_at.is_(None),
                VulnerabilityFinding.direct.is_(False),
            )
        )
        if not any(r.vuln_id == f.vuln_id and r.app_id in (None, app.id) for r in risks)
    ]


def refuse_relock(db: DbSession, app: App, sandbox_ready: bool) -> None:
    """CI mode refuses a security fix that needs a lockfile relock, and says what can make it."""
    found = needs_relock(db, app)

    if not found:
        return

    names = ", ".join(sorted({f"{f.package} {f.package_version}" for f in found}))
    other = " or Fix with AI in sandbox mode (Settings › AI)" if sandbox_ready else ""

    raise Conflict(
        f"Fix with AI in CI mode cannot regenerate lockfiles, and the fix of {names} (a transitive dependency) needs one: use Open fix PR on the Security tab, which bumps and relocks it{other}"
    )


def target_of(kind: str, run: int | None = None, ci_job: str = "") -> str:
    """What a run works on: the app's vulnerabilities, or one failed CI run."""
    if kind == "ci_fix_ai":
        return f"ci:{ci_job}:{run}"

    return SECURITY_TARGET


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
    mode: str = SANDBOX,
) -> str:
    """One active run per app and target: a second start answers the run that has not ended, whether its job runs or it waits on CI."""
    target = target_of(kind, run, ci_job)
    runs = AiFixRuns(db)
    active = runs.active(app.id, target)

    if active is not None:
        return active.job_id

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
        "mode": mode,
        "target": target,
        "brief": brief,
        "run": run,
        "ref": ref,
    }
    job = queue.enqueue(
        JOB,
        payload,
        organization_id=organization_id,
        app_id=app.id,
        dedupe_key=target,
        priority=USER,
    )

    try:
        runs.queued(job.id, payload)
        db.commit()
    except IntegrityError:
        db.rollback()
        active = AiFixRuns(db).active(app.id, target)

        if active is None:
            raise

        return active.job_id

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
        "mode": row.mode or SANDBOX,
        "status": row.status,
        "attempt": row.attempt,
        "max_attempts": MAX_ATTEMPTS if row.mode == CI else 0,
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
        "issue": (
            {"number": row.issue_number, "url": row.issue_url}
            if row.issue_number and row.issue_url
            else None
        ),
        "head_sha": row.head_sha or None,
        "events": events_of(row),
        "created_at": row.created_at,
        "finished_at": row.finished_at,
    }


__all__ = [
    "JOB",
    "MAX_ATTEMPTS",
    "cancel_run",
    "check_available",
    "needs_relock",
    "queue_ai_fix",
    "refuse_relock",
    "run_of",
    "run_view",
    "sandbox_of",
    "target_of",
    "transcript_of",
]

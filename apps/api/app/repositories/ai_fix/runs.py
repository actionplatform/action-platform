"""Each Fix with AI run: what it worked on, how it ended, the pull request it opened, the steps it went through and the transcript kept for audit."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from action_platform.core.ai.agent import AgentOutcome
from app.core.db.models import AiFixRun
from app.core.shared.clock import now

ENDED = ("pr_opened", "no_pr", "failed", "cancelled", "ready", "unverified")
ACTIVE = ("queued", "running", "waiting_ci")
WAITING = "waiting_ci"


def active_key(app_id: str, target: str) -> str:
    return f"{app_id}:{target}"[:255]


class AiFixRuns:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, job_id: str) -> AiFixRun | None:
        return self.db.get(AiFixRun, job_id)

    def active(self, app_id: str, target: str) -> AiFixRun | None:
        """The run of `app_id` on `target` that has not ended, if any."""
        return self.db.scalar(
            select(AiFixRun).where(AiFixRun.active_key == active_key(app_id, target))
        )

    def queued_once(self, job_id: str, payload: dict[str, Any]) -> str:
        """Record the queued run and commit; when another run of the same app and target is active, roll back and answer that run's job."""
        try:
            self.queued(job_id, payload)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            active = self.active(
                payload["app_id"], payload.get("target") or payload["kind"]
            )

            if active is None:
                raise

            return active.job_id

        return job_id

    def queued(self, job_id: str, payload: dict[str, Any]) -> AiFixRun:
        row = self.get(job_id)

        if row is None:
            target = payload.get("target") or payload["kind"]
            row = AiFixRun(
                job_id=job_id,
                organization_id=payload["organization_id"],
                app_id=payload["app_id"],
                kind=payload["kind"],
                mode=payload.get("mode") or "sandbox",
                target=target,
                active_key=active_key(payload["app_id"], target),
                user_id=payload.get("user_id"),
                status="queued",
                cancel_requested=False,
                brief=payload.get("brief"),
            )
            self.db.add(row)
            self.db.flush()

        return row

    def start(
        self,
        job_id: str,
        payload: dict[str, Any],
        base: str,
        branch: str,
        isolation: str,
    ) -> AiFixRun:
        row = self.queued(job_id, payload)
        row.status = "running"
        row.base = base
        row.branch = branch
        row.isolation = isolation
        self.step(row, "analyzing")
        self.db.flush()

        return row

    def step(self, row: AiFixRun, step: str, detail: str = "") -> None:
        """Add `step` to the run's timeline."""
        row.events = json.dumps(
            [
                *events_of(row),
                {"at": now().isoformat(), "step": step, "detail": detail},
            ]
        )

    def transcript(self, job_id: str, outcome: AgentOutcome) -> None:
        row = self.get(job_id)

        if row is None:
            return

        previous = transcript_of(row) if row.attempt > 1 else []
        row.summary = outcome.summary
        row.reason = outcome.reason
        row.transcript = json.dumps(
            [*previous, *(e.as_dict() for e in outcome.transcript)]
        )
        row.provider = outcome.provider
        row.model = outcome.model
        row.steps += outcome.steps
        row.input_tokens += outcome.usage.input_tokens
        row.output_tokens += outcome.usage.output_tokens
        self.db.flush()

    def ended(self, job_id: str, status: str, reason: str, tests: str = "") -> None:
        row = self.get(job_id)

        if row is None:
            return

        row.status = status
        row.reason = reason
        row.tests = tests or None
        row.finished_at = now()
        row.active_key = None
        row.next_check_at = None
        self.step(row, status, reason)
        self.db.flush()

    def opened(
        self, job_id: str, branch: str, number: int | None, url: str | None
    ) -> None:
        row = self.get(job_id)

        if row is None:
            return

        row.status = "pr_opened"
        row.branch = branch
        row.pr_number = number
        row.pr_url = url
        row.finished_at = now()
        row.active_key = None
        self.step(row, "pr_opened", f"#{number}" if number else "")
        self.db.flush()

    def issued(self, job_id: str, number: int, url: str, branch: str) -> None:
        row = self.get(job_id)

        if row is None:
            return

        row.issue_number = number
        row.issue_url = url
        row.branch = branch
        self.db.flush()

    def drafted(
        self,
        job_id: str,
        base_sha: str,
        head_sha: str,
        number: int,
        url: str,
    ) -> None:
        """The draft pull request is open on `head_sha`."""
        row = self.get(job_id)

        if row is None:
            return

        row.base_sha = base_sha
        row.head_sha = head_sha
        row.pr_number = number
        row.pr_url = url
        row.attempt = max(row.attempt, 1)
        self.step(row, "pr_opened", f"#{number}")
        self.db.flush()

    def onto(
        self,
        job_id: str,
        base_sha: str,
        head_sha: str,
        number: int,
        url: str,
    ) -> None:
        """The agent's change is committed on the head of the existing pull request `number`."""
        row = self.get(job_id)

        if row is None:
            return

        row.base_sha = base_sha
        row.head_sha = head_sha
        row.pr_number = number
        row.pr_url = url
        row.attempt = max(row.attempt, 1)
        self.step(row, "on_pull_request", f"#{number}")
        self.db.flush()

    def waiting(self, job_id: str, head_sha: str, check_at: datetime) -> None:
        """The app's CI runs on `head_sha`; the run holds no worker until `check_at`."""
        row = self.get(job_id)

        if row is None:
            return

        row.status = WAITING
        row.head_sha = head_sha
        row.waiting_since = now()
        row.next_check_at = check_at
        self.step(row, "ci_running", head_sha[:12])
        self.db.flush()

    def due(self, moment: datetime, limit: int = 100) -> list[AiFixRun]:
        """The runs waiting on CI whose next check came."""
        return list(
            self.db.scalars(
                select(AiFixRun)
                .where(AiFixRun.status == WAITING, AiFixRun.next_check_at <= moment)
                .order_by(AiFixRun.next_check_at)
                .limit(limit)
            )
        )

    def waiting_of(self, app_ids: list[str]) -> list[AiFixRun]:
        return list(
            self.db.scalars(
                select(AiFixRun).where(
                    AiFixRun.status == WAITING, AiFixRun.app_id.in_(app_ids)
                )
            )
        )

    def checked(self, job_id: str, head_sha: str, check_at: datetime) -> None:
        """CI has not finished on `head_sha`: look again at `check_at`."""
        row = self.get(job_id)

        if row is None:
            return

        if head_sha and head_sha != row.head_sha:
            row.head_sha = head_sha
            self.step(row, "ci_running", head_sha[:12])

        row.next_check_at = check_at
        self.db.flush()

    def attempting(self, job_id: str, attempt: int, why: str) -> None:
        """CI failed: attempt `attempt` of the agent starts on the same branch."""
        row = self.get(job_id)

        if row is None:
            return

        row.status = "running"
        row.attempt = attempt
        row.next_check_at = None
        row.reason = why
        self.step(row, "attempt", f"{attempt}: {why}")
        self.db.flush()

    def cancel(self, job_id: str) -> AiFixRun | None:
        """Ask a running run to stop; one waiting on CI holds no job and ends at once, its pull request left a draft."""
        row = self.get(job_id)

        if row is None or row.status in ENDED:
            return row

        if row.status == WAITING:
            self.ended(job_id, "cancelled", "cancelled while CI ran")

            return row

        row.cancel_requested = True
        self.db.flush()

        return row

    def cancel_requested(self, job_id: str) -> bool:
        row = self.get(job_id)

        return bool(row and row.cancel_requested)


def events_of(row: AiFixRun) -> list[dict[str, Any]]:
    try:
        data = json.loads(row.events or "[]")
    except ValueError:
        return []

    return data if isinstance(data, list) else []


def transcript_of(row: AiFixRun) -> list[dict[str, Any]]:
    try:
        data = json.loads(row.transcript or "[]")
    except ValueError:
        return []

    return data if isinstance(data, list) else []

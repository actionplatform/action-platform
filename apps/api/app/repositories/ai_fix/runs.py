"""Each Fix with AI run: what it worked on, how it ended, the pull request it opened, and the transcript kept for audit."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session as DbSession

from action_platform.core.ai.agent import AgentOutcome
from app.core.db.models import AiFixRun
from app.core.shared.clock import now

ENDED = ("pr_opened", "no_pr", "failed", "cancelled")


class AiFixRuns:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, job_id: str) -> AiFixRun | None:
        return self.db.get(AiFixRun, job_id)

    def queued(self, job_id: str, payload: dict[str, Any]) -> AiFixRun:
        row = self.get(job_id)

        if row is None:
            row = AiFixRun(
                job_id=job_id,
                organization_id=payload["organization_id"],
                app_id=payload["app_id"],
                kind=payload["kind"],
                user_id=payload.get("user_id"),
                status="queued",
                cancel_requested=False,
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
        self.db.flush()

        return row

    def transcript(self, job_id: str, outcome: AgentOutcome) -> None:
        row = self.get(job_id)

        if row is None:
            return

        row.summary = outcome.summary
        row.reason = outcome.reason
        row.transcript = json.dumps([e.as_dict() for e in outcome.transcript])
        row.provider = outcome.provider
        row.model = outcome.model
        row.steps = outcome.steps
        row.input_tokens = outcome.usage.input_tokens
        row.output_tokens = outcome.usage.output_tokens
        self.db.flush()

    def ended(self, job_id: str, status: str, reason: str, tests: str = "") -> None:
        row = self.get(job_id)

        if row is None:
            return

        row.status = status
        row.reason = reason
        row.tests = tests or None
        row.finished_at = now()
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
        self.db.flush()

    def cancel(self, job_id: str) -> AiFixRun | None:
        row = self.get(job_id)

        if row is not None and row.status not in ENDED:
            row.cancel_requested = True
            self.db.flush()

        return row

    def cancel_requested(self, job_id: str) -> bool:
        row = self.get(job_id)

        return bool(row and row.cancel_requested)


def transcript_of(row: AiFixRun) -> list[dict[str, Any]]:
    try:
        data = json.loads(row.transcript or "[]")
    except ValueError:
        return []

    return data if isinstance(data, list) else []

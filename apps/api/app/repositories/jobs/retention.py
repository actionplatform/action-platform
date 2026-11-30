"""Finished jobs past the retention, and their logs, deleted in batches; a job a deployment or its steps, a release check, a change run or an AI fix points at stays."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, union
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import (
    AiFixRun,
    ChangeRun,
    Deployment,
    DeploymentStep,
    Job,
    JobLog,
    ReleaseReadiness,
)
from app.repositories.base import affected

BATCH = 500
REFERENCES: tuple[Any, ...] = (
    Deployment.job_id,
    DeploymentStep.job_id,
    ReleaseReadiness.job_id,
    ChangeRun.release_job_id,
    ChangeRun.deploy_job_id,
    AiFixRun.job_id,
)


class JobRetention:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def forget_done(self, before: datetime) -> tuple[int, int]:
        """(jobs, log lines) deleted: every `done` job created before `before` that nothing references."""
        jobs = lines = 0

        while ids := self._expired(before):
            lines += self._delete(delete(JobLog).where(JobLog.job_id.in_(ids)))
            jobs += self._delete(delete(Job).where(Job.id.in_(ids)))

        return jobs, lines

    def _expired(self, before: datetime) -> list[str]:
        referenced = union(
            *(select(column).where(column.is_not(None)) for column in REFERENCES)
        )

        return list(
            self.db.scalars(
                select(Job.id)
                .where(
                    Job.status == "done",
                    Job.created_at < before,
                    Job.id.not_in(referenced),
                )
                .limit(BATCH)
            )
        )

    def _delete(self, statement: Any) -> int:
        return affected(self.db, statement)

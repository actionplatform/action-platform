"""The lines a job wrote, by sequence number."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import JobLog


class JobLogStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def after(self, job_id: str, after: int, limit: int) -> list[JobLog]:
        return list(
            self.db.scalars(
                select(JobLog)
                .where(JobLog.job_id == job_id, JobLog.seq >= after)
                .order_by(JobLog.seq)
                .limit(limit)
            )
        )

    def count(self, job_id: str) -> int:
        return int(
            self.db.scalar(
                select(func.count()).select_from(JobLog).where(JobLog.job_id == job_id)
            )
            or 0
        )

    def add(self, job_id: str, line: str, at: datetime) -> None:
        """One more line after the last the job wrote."""
        self.db.add(JobLog(job_id=job_id, seq=self.count(job_id), line=line, at=at))

    def forget(self, job_id: str) -> None:
        self.db.execute(delete(JobLog).where(JobLog.job_id == job_id))

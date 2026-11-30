"""Finished jobs of a kind, newest first."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Job


class JobHistory:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def done(
        self, kind: str, organization_id: str, job_id: str | None, limit: int
    ) -> list[Job]:
        """The organization's finished jobs of `kind`, newest first; only `job_id` when given."""
        query = select(Job).where(
            Job.kind == kind,
            Job.organization_id == organization_id,
            Job.status == "done",
        )

        if job_id:
            return list(self.db.scalars(query.where(Job.id == job_id)))

        return list(self.db.scalars(query.order_by(Job.created_at.desc()).limit(limit)))

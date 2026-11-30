"""Whether jobs of a kind are still waiting or running."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Job


class ActiveJobs:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def any_of(self, kind: str, app_ids: Sequence[str]) -> bool:
        if not app_ids:
            return False

        return (
            self.db.scalar(
                select(Job.id).where(
                    Job.kind == kind,
                    Job.app_id.in_(app_ids),
                    Job.status.in_(("queued", "running")),
                )
            )
            is not None
        )

"""Which apps have jobs of a kind in some state."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Job


class JobApps:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def with_jobs(
        self, kind: str, statuses: Sequence[str], organization_ids: Sequence[str]
    ) -> set[str]:
        """The apps of `organization_ids` with a `kind` job in one of `statuses`."""
        if not organization_ids:
            return set()

        return set(
            self.db.scalars(
                select(Job.app_id)
                .where(
                    Job.kind == kind,
                    Job.organization_id.in_(organization_ids),
                    Job.status.in_(statuses),
                    Job.app_id.is_not(None),
                )
                .distinct()
            )
        )

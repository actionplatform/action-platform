"""The deployments still to be confirmed at their destination."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Deployment
from app.core.shared.clock import now

LEGACY_UNVERIFIED = "the run succeeded but % is not at %"


class VerificationStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def pending(self, app_id: str) -> list[Deployment]:
        """Successes never verified, deployments left `unverified` and runs that failed only because the destination did not list the version yet."""
        return list(
            self.db.scalars(
                select(Deployment).where(
                    Deployment.app_id == app_id,
                    Deployment.verified_at.is_(None),
                    or_(
                        Deployment.status.in_(("success", "unverified")),
                        (Deployment.status == "failure")
                        & Deployment.error.like(LEGACY_UNVERIFIED),
                    ),
                )
            )
        )

    def confirm(self, found: dict[str, str | None]) -> None:
        """Each deployment in `found` is at its destination, at the url given."""
        if not found:
            return

        for row in self.db.scalars(select(Deployment).where(Deployment.id.in_(found))):
            row.status = "verified"
            row.verified_at = now()
            row.error = None
            row.url = row.url or found[row.id]

        self.db.flush()

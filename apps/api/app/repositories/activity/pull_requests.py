"""The `pull_request` rows imported from an app's code host."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.context import PullRequestReview, PullRequestRow
from app.core.db.models import PullRequest
from app.repositories.pagination import paginate
from app.schemas.common import Page


class PullRequestStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def by_number(self, app_id: str, number: int) -> PullRequest | None:
        return self.db.scalar(
            select(PullRequest).where(
                PullRequest.app_id == app_id, PullRequest.number == number
            )
        )

    def open_of(self, app_ids: list[str]) -> list[PullRequest]:
        return list(
            self.db.scalars(
                select(PullRequest).where(
                    PullRequest.app_id.in_(app_ids), PullRequest.state == "open"
                )
            )
        )

    def open_newest_first(self, app_id: str) -> list[PullRequest]:
        return list(
            self.db.scalars(
                select(PullRequest)
                .where(PullRequest.app_id == app_id, PullRequest.state == "open")
                .order_by(PullRequest.number.desc())
            )
        )

    def is_open_head(self, app_id: str, head: str) -> bool:
        return (
            self.db.scalar(
                select(PullRequest.id)
                .where(
                    PullRequest.app_id == app_id,
                    PullRequest.state == "open",
                    PullRequest.head == head,
                )
                .limit(1)
            )
            is not None
        )

    def latest_update(self, app_id: str) -> datetime | None:
        return self.db.scalar(
            select(func.max(PullRequest.updated_at)).where(PullRequest.app_id == app_id)
        )

    def upsert(self, app_id: str, remote: list[PullRequestRow]) -> None:
        by_number = {
            r.number: r
            for r in self.db.scalars(
                select(PullRequest).where(PullRequest.app_id == app_id)
            )
        }

        for item in remote:
            row = by_number.get(item.number)

            if row is None:
                row = PullRequest(id=str(uuid.uuid4()), app_id=app_id)
                self.db.add(row)

            for key, value in asdict(item).items():
                setattr(row, key, value)

        self.db.flush()

    def unreviewed(
        self, app_id: str, merged_since: datetime, limit: int
    ) -> list[PullRequest]:
        """Open pull requests and those merged since `merged_since` not read yet or changed since, the latest updated first."""
        return list(
            self.db.scalars(
                select(PullRequest)
                .where(
                    PullRequest.app_id == app_id,
                    PullRequest.state != "closed",
                    or_(
                        PullRequest.reviewed_at.is_(None),
                        PullRequest.updated_at > PullRequest.reviewed_at,
                    ),
                    or_(
                        PullRequest.state == "open",
                        PullRequest.merged_at >= merged_since,
                    ),
                )
                .order_by(PullRequest.updated_at.desc())
                .limit(limit)
            )
        )

    def reviewed(self, reviews: dict[str, PullRequestReview], at: datetime) -> None:
        if not reviews:
            return

        for row in self.db.scalars(
            select(PullRequest).where(PullRequest.id.in_(reviews))
        ):
            review = reviews[row.id]
            row.first_commit_at = review.first_commit_at
            row.first_review_at = review.first_review_at
            row.approved = review.approved
            row.reviewed_at = at

        self.db.flush()

    def page(
        self, app_id: str, page: int, per: int, head: str | None = None
    ) -> Page[PullRequest]:
        """The app's pull requests, most recently updated first; only those from `head` when given."""
        stmt = select(PullRequest).where(PullRequest.app_id == app_id)

        if head is not None:
            stmt = stmt.where(PullRequest.head == head)

        return paginate(
            self.db, stmt.order_by(PullRequest.updated_at.desc()), page, per
        )

    def newest_first(self, app_id: str) -> list[PullRequest]:
        return list(
            self.db.scalars(
                select(PullRequest)
                .where(PullRequest.app_id == app_id)
                .order_by(PullRequest.updated_at.desc())
            )
        )

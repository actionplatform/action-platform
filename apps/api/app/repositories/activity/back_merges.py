"""Each pull request that brings the stable branch back into develop: opened, waiting on CI, pending on what blocks it, merged or closed."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import BackMerge

ACTIVE = ("waiting", "pending")
ENDED = ("merged", "closed", "failed")


class BackMerges:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, id: str) -> BackMerge | None:
        return self.db.get(BackMerge, id)

    def open_of(self, app_id: str) -> BackMerge | None:
        """The app's back-merge that has not ended, if any."""
        return self.db.scalar(
            select(BackMerge)
            .where(BackMerge.app_id == app_id, BackMerge.status.in_(ACTIVE))
            .order_by(BackMerge.created_at.desc())
            .limit(1)
        )

    def latest(self, app_id: str) -> BackMerge | None:
        return self.db.scalar(
            select(BackMerge)
            .where(BackMerge.app_id == app_id)
            .order_by(BackMerge.created_at.desc())
            .limit(1)
        )

    def opened(
        self,
        organization_id: str,
        app_id: str,
        fields: dict[str, Any],
        missing: list[dict[str, str]],
    ) -> BackMerge:
        row = BackMerge(
            id=str(uuid.uuid4()),
            organization_id=organization_id,
            app_id=app_id,
            missing=json.dumps(missing),
            **fields,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def due(self, at: datetime) -> list[BackMerge]:
        return list(
            self.db.scalars(
                select(BackMerge).where(
                    BackMerge.status.in_(ACTIVE), BackMerge.next_check_at <= at
                )
            )
        )

    def active_of(self, app_ids: list[str]) -> list[BackMerge]:
        return list(
            self.db.scalars(
                select(BackMerge).where(
                    BackMerge.app_id.in_(app_ids), BackMerge.status.in_(ACTIVE)
                )
            )
        )

    def change(self, id: str, **fields: Any) -> BackMerge | None:
        row = self.get(id)

        if row is None:
            return None

        for name, value in fields.items():
            setattr(row, name, value)

        self.db.flush()

        return row


def missing_of(row: BackMerge) -> list[dict[str, str]]:
    try:
        found = json.loads(row.missing or "[]")
    except ValueError:
        return []

    return found if isinstance(found, list) else []

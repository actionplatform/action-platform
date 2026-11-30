"""The `ci_run` rows imported from an app's CI server."""

from __future__ import annotations

import uuid
from dataclasses import asdict

from sqlalchemy import Select, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.context import Run
from app.core.db.models import CiRun
from app.core.shared.clock import now
from app.repositories.pagination import paginate
from app.schemas.common import Page


class CiRunStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def upsert(self, app_id: str, source: str, remote: list[Run]) -> int:
        """Each of `remote` written over the row with its source and number, or added."""
        by_number = {
            (r.source, r.number): r
            for r in self.db.scalars(select(CiRun).where(CiRun.app_id == app_id))
        }
        moment = now()

        for item in remote:
            row = by_number.get((source, item.number))

            if row is None:
                row = CiRun(id=str(uuid.uuid4()), app_id=app_id, source=source)
                self.db.add(row)

            for key, value in asdict(item).items():
                setattr(row, key, value)

            row.synced_at = moment

        self.db.flush()

        return len(remote)

    def page(
        self, app_id: str, page: int, per: int, branch: str | None = None
    ) -> Page[CiRun]:
        """The app's runs, newest first, `per` to a page; only `branch`'s when given."""
        return paginate(self.db, self._of(app_id, branch), page, per)

    @staticmethod
    def _of(app_id: str, branch: str | None) -> Select[CiRun]:
        stmt = select(CiRun).where(CiRun.app_id == app_id)

        if branch is not None:
            stmt = stmt.where(CiRun.branch == branch)

        return stmt.order_by(CiRun.number.desc())

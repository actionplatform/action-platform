"""The `ci_run` rows imported from an app's CI server."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import asdict

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.context import Run
from app.core.db.models import CiRun
from app.core.shared.clock import now
from app.repositories.pagination import paginate
from app.schemas.common import Page


class CiRunStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def id_of(
        self, app_id: str, source: str, number: int, url: str | None = None
    ) -> str | None:
        query = select(CiRun.id).where(
            CiRun.app_id == app_id, CiRun.source == source, CiRun.number == number
        )

        if url:
            query = query.where(CiRun.url == url)

        return self.db.scalar(query)

    def upsert(self, app_id: str, source: str, remote: list[Run], job: str = "") -> int:
        """Each of `remote` written over the row with its source, job and number, or added."""
        by_number = {
            (r.source, r.job, r.number): r
            for r in self.db.scalars(select(CiRun).where(CiRun.app_id == app_id))
        }
        moment = now()

        for item in remote:
            row = by_number.get((source, job, item.number))

            if row is None:
                row = CiRun(id=str(uuid.uuid4()), app_id=app_id, source=source, job=job)
                self.db.add(row)

            for key, value in asdict(item).items():
                setattr(row, key, value)

            row.synced_at = moment

        self.db.flush()

        return len(remote)

    def page(
        self,
        app_id: str,
        page: int,
        per: int,
        refs: Collection[str] | None = None,
        shas: Collection[str] | None = None,
        source: str | None = None,
    ) -> Page[CiRun]:
        """The app's runs, newest first, `per` to a page; only those on one of `refs` or at one of `shas` when either is given, and of one `source` when named."""
        return paginate(self.db, self._of(app_id, refs, shas, source), page, per)

    @staticmethod
    def _of(
        app_id: str,
        refs: Collection[str] | None,
        shas: Collection[str] | None,
        source: str | None = None,
    ) -> Select[CiRun]:
        stmt = select(CiRun).where(CiRun.app_id == app_id)

        if source:
            stmt = stmt.where(CiRun.source == source)

        if refs is not None or shas is not None:
            stmt = stmt.where(
                or_(CiRun.branch.in_(refs or []), CiRun.sha.in_(shas or []))
            )

        return stmt.order_by(CiRun.started_at.desc().nulls_last(), CiRun.number.desc())

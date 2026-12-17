"""The `ci_run` rows imported from an app's CI server."""

from __future__ import annotations

import uuid
from collections.abc import Collection

from sqlalchemy import Select, or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session as DbSession

from action_platform.core.context import Run
from app.core.db.models import CiRun
from app.core.shared.clock import now
from app.repositories.pagination import paginate
from app.schemas.common import Page

KEY = ("app_id", "source", "job", "number")
FIELDS = (
    "status",
    "name",
    "url",
    "branch",
    "sha",
    "trigger",
    "started_at",
    "duration_ms",
    "synced_at",
)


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
        """Each of `remote` written over the row with its source, job and number, or added, in one statement two syncs can run at once."""
        latest = {item.number: item for item in remote}

        if not latest:
            return 0

        moment = now()
        values = [
            {
                "id": str(uuid.uuid4()),
                "app_id": app_id,
                "source": source,
                "job": job,
                "number": item.number,
                **{f: getattr(item, f) for f in FIELDS if f != "synced_at"},
                "synced_at": moment,
            }
            for item in latest.values()
        ]
        dialect = self.db.get_bind().dialect.name

        if dialect == "mysql":
            mysql = mysql_insert(CiRun).values(values)
            self.db.execute(
                mysql.on_duplicate_key_update({f: mysql.inserted[f] for f in FIELDS})
            )
        else:
            insert = postgresql_insert if dialect == "postgresql" else sqlite_insert
            statement = insert(CiRun).values(values)
            self.db.execute(
                statement.on_conflict_do_update(
                    index_elements=list(KEY),
                    set_={f: statement.excluded[f] for f in FIELDS},
                )
            )

        self.db.expire_all()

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

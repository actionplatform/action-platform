from __future__ import annotations

from sqlalchemy import select

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.services.secrets.models import SecretAccessLog
from app.shared.db import DbSession


class AccessLogStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def add(self, **values: object) -> SecretAccessLog:
        row = SecretAccessLog(id=new_id(), created_at=now(), **values)
        self.db.add(row)
        self.db.flush()

        return row

    def of_app(self, app_id: str, limit: int) -> list[SecretAccessLog]:
        return list(
            self.db.scalars(
                select(SecretAccessLog)
                .where(SecretAccessLog.app_id == app_id)
                .order_by(SecretAccessLog.created_at.desc(), SecretAccessLog.id.desc())
                .limit(limit)
            )
        )

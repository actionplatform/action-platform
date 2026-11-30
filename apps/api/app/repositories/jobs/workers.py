"""The workers' heartbeats."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import Worker
from app.repositories.base import affected


class WorkerStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def every(self) -> list[Worker]:
        return list(self.db.scalars(select(Worker).order_by(Worker.name)))

    def forget_before(self, moment: datetime) -> int:
        return affected(self.db, delete(Worker).where(Worker.last_seen < moment))

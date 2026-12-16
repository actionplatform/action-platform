from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.modules.live.models import LiveRoutine, LiveRoutineRun
from app.modules.live.repositories.tasks import Reach
from app.repositories.base import affected


class RoutineRows:
    db: DbSession

    def routine(
        self, organization_id: str, machine_id: str, routine_id: str
    ) -> LiveRoutine | None:
        return self.db.scalars(
            select(LiveRoutine).where(
                LiveRoutine.organization_id == organization_id,
                LiveRoutine.machine_id == machine_id,
                LiveRoutine.routine_id == routine_id,
            )
        ).one_or_none()

    def routine_by_key(self, organization_id: str, key: str) -> LiveRoutine | None:
        return self.db.scalars(
            select(LiveRoutine).where(
                LiveRoutine.organization_id == organization_id, LiveRoutine.id == key
            )
        ).one_or_none()

    def routines(
        self, organization_id: str, reach: Reach, project_id: str | None
    ) -> list[LiveRoutine]:
        query = select(LiveRoutine).where(
            LiveRoutine.organization_id == organization_id,
            reach.where(LiveRoutine.project_id, LiveRoutine.person_id),
        )

        if project_id:
            query = query.where(LiveRoutine.project_id == project_id)

        return list(self.db.scalars(query.order_by(LiveRoutine.name, LiveRoutine.id)))

    def runs(self, routine_key: str, limit: int) -> list[LiveRoutineRun]:
        return list(
            self.db.scalars(
                select(LiveRoutineRun)
                .where(LiveRoutineRun.routine_id == routine_key)
                .order_by(LiveRoutineRun.id.desc())
                .limit(limit)
            )
        )

    def forget_runs(self, organization_id: str, before: datetime) -> int:
        keys = select(LiveRoutine.id).where(
            LiveRoutine.organization_id == organization_id
        )

        return affected(
            self.db,
            delete(LiveRoutineRun).where(
                LiveRoutineRun.routine_id.in_(keys), LiveRoutineRun.at < before
            ),
        )

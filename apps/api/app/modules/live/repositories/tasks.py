from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session as DbSession
from sqlalchemy.sql.elements import ColumnElement

from app.modules.live.models import LiveLogLine, LiveTask, LiveTaskStage, LiveTaskStep
from app.modules.live.schemas import TaskFilter
from app.repositories.base import affected


@dataclass(frozen=True)
class Reach:
    """The rows a viewer may read: every one of the `full` projects, and in the `own` projects only those `person_id` published."""

    full: frozenset[str]
    own: frozenset[str]
    person_id: str

    def where(
        self, project: InstrumentedAttribute[str], person: InstrumentedAttribute[str]
    ) -> ColumnElement[bool]:
        return or_(
            project.in_(list(self.full)),
            and_(project.in_(list(self.own)), person == self.person_id),
        )


class TaskRows:
    db: DbSession

    def task(
        self, organization_id: str, machine_id: str, task_id: str
    ) -> LiveTask | None:
        return self.db.scalars(
            select(LiveTask).where(
                LiveTask.organization_id == organization_id,
                LiveTask.machine_id == machine_id,
                LiveTask.task_id == task_id,
            )
        ).one_or_none()

    def task_by_key(self, organization_id: str, key: str) -> LiveTask | None:
        return self.db.scalars(
            select(LiveTask).where(
                LiveTask.organization_id == organization_id, LiveTask.id == key
            )
        ).one_or_none()

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def tasks(
        self,
        organization_id: str,
        reach: Reach,
        found: TaskFilter,
        after: tuple[datetime, str] | None,
        limit: int,
    ) -> list[LiveTask]:
        """The tasks the reach allows, newest first, after the (started_at, id) of the last one read."""
        query = select(LiveTask).where(
            LiveTask.organization_id == organization_id,
            reach.where(LiveTask.project_id, LiveTask.person_id),
        )

        if found.project_id:
            query = query.where(LiveTask.project_id == found.project_id)

        if found.status:
            query = query.where(LiveTask.status == found.status)

        if found.source:
            query = query.where(LiveTask.source_kind == found.source)

        if after is not None:
            started, key = after
            query = query.where(
                or_(
                    LiveTask.started_at < started,
                    and_(LiveTask.started_at == started, LiveTask.id < key),
                )
            )

        return list(
            self.db.scalars(
                query.order_by(LiveTask.started_at.desc(), LiveTask.id.desc()).limit(
                    limit
                )
            )
        )

    def stages(self, task_key: str) -> list[LiveTaskStage]:
        return list(
            self.db.scalars(
                select(LiveTaskStage)
                .where(LiveTaskStage.task_id == task_key)
                .order_by(LiveTaskStage.id)
            )
        )

    def last_stage(self, task_key: str) -> LiveTaskStage | None:
        return self.db.scalars(
            select(LiveTaskStage)
            .where(LiveTaskStage.task_id == task_key)
            .order_by(LiveTaskStage.id.desc())
            .limit(1)
        ).one_or_none()

    def step(self, task_key: str, app_name: str, step_id: str) -> LiveTaskStep | None:
        return self.db.scalars(
            select(LiveTaskStep).where(
                LiveTaskStep.task_id == task_key,
                LiveTaskStep.app_name == app_name,
                LiveTaskStep.step_id == step_id,
            )
        ).one_or_none()

    def steps(self, task_key: str) -> list[LiveTaskStep]:
        return list(
            self.db.scalars(
                select(LiveTaskStep)
                .where(LiveTaskStep.task_id == task_key)
                .order_by(LiveTaskStep.id)
            )
        )

    def line_count(self, task_key: str) -> int:
        return (
            self.db.scalar(
                select(func.max(LiveLogLine.line_no)).where(
                    LiveLogLine.task_id == task_key
                )
            )
            or 0
        )

    def lines(self, task_key: str, after: int, limit: int) -> list[LiveLogLine]:
        return list(
            self.db.scalars(
                select(LiveLogLine)
                .where(LiveLogLine.task_id == task_key, LiveLogLine.line_no > after)
                .order_by(LiveLogLine.line_no)
                .limit(limit)
            )
        )

    def forget_tasks(self, organization_id: str, before: datetime) -> int:
        """Tasks that ended before `before` (or started before it and never ended), with their stages and lines."""
        ended = func.coalesce(LiveTask.finished_at, LiveTask.started_at)
        keys = select(LiveTask.id).where(
            LiveTask.organization_id == organization_id, ended < before
        )
        affected(self.db, delete(LiveLogLine).where(LiveLogLine.task_id.in_(keys)))
        affected(self.db, delete(LiveTaskStage).where(LiveTaskStage.task_id.in_(keys)))
        affected(self.db, delete(LiveTaskStep).where(LiveTaskStep.task_id.in_(keys)))

        return affected(
            self.db,
            delete(LiveTask).where(
                LiveTask.organization_id == organization_id, ended < before
            ),
        )

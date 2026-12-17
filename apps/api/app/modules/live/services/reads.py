"""The snapshot the web loads before it follows the stream: tasks, their lines, routines, runs and machines, each row judged by the visibility function."""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.db.models import Project
from app.core.errors import Invalid, NotFound
from app.core.shared.clock import now
from app.modules.live.models import LiveMachine, LiveRoutine, LiveTask
from app.modules.live.repositories import LiveStore
from app.modules.live.schemas import (
    LiveStatus,
    LogLineView,
    LogPage,
    Machines,
    MachineView,
    Named,
    PublishProject,
    Routines,
    RoutineView,
    Runs,
    RunView,
    StageView,
    StepView,
    TaskDetail,
    TaskFilter,
    TaskLinksView,
    TaskPage,
    TaskSourceView,
    TaskView,
)
from app.modules.live.services.sharing import SharingMap
from app.modules.live.services.visibility import Level, Viewer
from app.shared.db import DbSession

ONLINE = timedelta(seconds=90)
MAX_PAGE = 100


def online(last_seen_at: datetime, moment: datetime) -> bool:
    """A heartbeat in the last 90 seconds."""
    return moment - last_seen_at < ONLINE


def encode_cursor(row: LiveTask) -> str:
    raw = f"{row.started_at.isoformat()}|{row.id}".encode()

    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        started, key = raw.split("|", 1)

        return datetime.fromisoformat(started), key
    except (ValueError, UnicodeDecodeError, binascii.Error):
        raise Invalid("cursor is not one this API returned") from None


def _names(value: str) -> list[str]:
    return list(json.loads(value or "[]"))


class LiveReads:
    def __init__(self, db: DbSession) -> None:
        self.store = LiveStore(db)

    def tasks(
        self,
        organization_id: str,
        viewer: Viewer,
        found: TaskFilter,
        cursor: str | None,
        limit: int,
    ) -> TaskPage:
        sharing = SharingMap.of_organization(self.store, organization_id)
        limit = max(1, min(limit, MAX_PAGE))
        rows = self.store.tasks(
            organization_id,
            sharing.reach(viewer),
            found,
            decode_cursor(cursor) if cursor else None,
            limit + 1,
        )
        machines = self.store.machines_by_id(
            organization_id, {r.machine_id for r in rows}
        )
        items = [
            self._task(row, sharing, viewer, machines.get(row.machine_id))
            for row in rows[:limit]
        ]

        return TaskPage(
            items=items,
            next_cursor=encode_cursor(rows[limit - 1]) if len(rows) > limit else None,
        )

    def task(self, organization_id: str, viewer: Viewer, key: str) -> TaskDetail:
        row, sharing = self._visible_task(organization_id, viewer, key)
        machine = self.store.machine(organization_id, row.machine_id)
        view = self._task(row, sharing, viewer, machine)
        logs = view.detail == "logs"

        return TaskDetail(
            **view.model_dump(),
            stages=[
                StageView(stage=s.stage, status=s.status, at=s.at)
                for s in self.store.stages(row.id)
            ],
            steps=[
                StepView(
                    step_id=s.step_id,
                    app_name=s.app_name,
                    title=s.title,
                    tool=s.tool,
                    effect=s.effect,
                    status=s.status,
                    output=s.output if logs else None,
                    error=s.error if logs else None,
                    at=s.at,
                )
                for s in self.store.steps(row.id)
            ],
        )

    def logs(
        self, organization_id: str, viewer: Viewer, key: str, after: int, limit: int
    ) -> LogPage:
        row, sharing = self._visible_task(organization_id, viewer, key)

        if sharing.level(viewer, row.project_id, row.person_id) is not Level.LOGS:
            return LogPage(lines=[], detail="status_only")

        lines = self.store.lines(row.id, max(after, 0), max(1, min(limit, 1000)))

        return LogPage(
            lines=[
                LogLineView(
                    line_no=line.line_no,
                    at=line.at,
                    text=line.text,
                    step_id=line.step_id,
                )
                for line in lines
            ],
            detail="logs",
            next_after=lines[-1].line_no if lines else None,
        )

    def routines(
        self, organization_id: str, viewer: Viewer, project_id: str | None
    ) -> Routines:
        sharing = SharingMap.of_organization(self.store, organization_id)
        rows = self.store.routines(organization_id, sharing.reach(viewer), project_id)
        machines = self.store.machines_by_id(
            organization_id, {r.machine_id for r in rows}
        )
        moment = now()

        return Routines(
            items=[
                self._routine(row, sharing, machines.get(row.machine_id), moment)
                for row in rows
            ]
        )

    def runs(self, organization_id: str, viewer: Viewer, key: str, limit: int) -> Runs:
        row = self.store.routine_by_key(organization_id, key)
        sharing = SharingMap.of_organization(self.store, organization_id)

        if row is None or (
            sharing.level(viewer, row.project_id, row.person_id) is Level.NONE
        ):
            raise NotFound("routine not found")

        return Runs(
            items=[
                RunView(
                    run_id=run.run_id,
                    status=run.status,
                    task_ids=_names(run.task_ids),
                    reason=run.reason,
                    at=run.at,
                )
                for run in self.store.runs(row.id, max(1, min(limit, MAX_PAGE)))
            ]
        )

    def machines(self, organization_id: str, viewer: Viewer) -> Machines:
        sharing = SharingMap.of_organization(self.store, organization_id)
        rows = self.store.machines(organization_id)
        projects = self.store.machine_projects(
            organization_id, [r.machine_id for r in rows]
        )
        moment = now()

        return Machines(
            items=[
                self._machine(row, moment)
                for row in rows
                if machine_visible(viewer, row, projects.get(row.machine_id), sharing)
            ]
        )

    def status(
        self,
        organization_id: str,
        reaches: Callable[[Project], bool],
        may_publish: Callable[[Project], bool],
    ) -> LiveStatus:
        """What the publisher's link shows: whether the caller may publish into any project they reach, and which of those share."""
        reached = [p for p in self.store.projects(organization_id) if reaches(p)]
        settings = self.store.settings([p.id for p in reached])

        return LiveStatus(
            can_publish=any(may_publish(p) for p in reached),
            projects=[
                PublishProject(
                    id=p.id,
                    name=p.name,
                    enabled=p.id in settings and settings[p.id].enabled,
                )
                for p in reached
            ],
        )

    def _visible_task(
        self, organization_id: str, viewer: Viewer, key: str
    ) -> tuple[LiveTask, SharingMap]:
        row = self.store.task_by_key(organization_id, key)

        if row is None:
            raise NotFound("task not found")

        sharing = SharingMap.of_projects(self.store, [row.project_id])

        if sharing.level(viewer, row.project_id, row.person_id) is Level.NONE:
            raise NotFound("task not found")

        return row, sharing

    @staticmethod
    def _task(
        row: LiveTask,
        sharing: SharingMap,
        viewer: Viewer,
        machine: LiveMachine | None,
    ) -> TaskView:
        level = sharing.level(viewer, row.project_id, row.person_id)
        end = row.finished_at or now()

        return TaskView(
            key=row.id,
            task_id=row.task_id,
            title=row.title,
            status=row.status,
            stage=row.stage,
            source=TaskSourceView(kind=row.source_kind, routine_key=row.routine_key),
            machine=Named(
                id=row.machine_id, name=machine.name if machine else row.machine_id
            ),
            project=Named(id=row.project_id, name=sharing.name(row.project_id)),
            app_name=row.app_name,
            started_at=row.started_at,
            finished_at=row.finished_at,
            elapsed_seconds=max(0, int((end - row.started_at).total_seconds())),
            links=TaskLinksView(
                issue_url=row.issue_url, pull_request_url=row.pull_request_url
            ),
            summary=row.summary,
            detail="logs" if level is Level.LOGS else "status",
        )

    @staticmethod
    def _routine(
        row: LiveRoutine,
        sharing: SharingMap,
        machine: LiveMachine | None,
        moment: datetime,
    ) -> RoutineView:
        return RoutineView(
            key=row.id,
            routine_id=row.routine_id,
            name=row.name,
            schedule_label=row.schedule_label,
            cron=row.cron,
            state=row.state,
            autonomy=row.autonomy,
            app_names=_names(row.app_names),
            skill_names=_names(row.skill_names),
            next_run_at=row.next_run_at,
            last_run_at=row.last_run_at,
            machine=Named(
                id=row.machine_id, name=machine.name if machine else row.machine_id
            ),
            online=machine is not None and online(machine.last_seen_at, moment),
            project=Named(id=row.project_id, name=sharing.name(row.project_id)),
        )

    @staticmethod
    def _machine(row: LiveMachine, moment: datetime) -> MachineView:
        return MachineView(
            id=row.machine_id,
            name=row.name,
            os=row.os,
            studio_version=row.studio_version,
            online=online(row.last_seen_at, moment),
            last_seen_at=row.last_seen_at,
            running_tasks=row.running_tasks,
            active_routines=row.active_routines,
        )


def machine_visible(
    viewer: Viewer,
    machine: LiveMachine,
    projects: set[str] | None,
    sharing: SharingMap,
) -> bool:
    """The viewer's own machine, or one that published into a project whose activity from that machine's person the viewer sees."""
    if machine.organization_id not in viewer.roles:
        return False

    if machine.person_id == viewer.person_id:
        return True

    return any(
        sharing.level(viewer, project_id, machine.person_id) is not Level.NONE
        for project_id in projects or ()
    )

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.ids import new_id
from app.modules.live.models import LiveMachine, LiveRoutine, LiveTask
from app.repositories.base import affected


class MachineRows:
    db: DbSession

    def machine(self, organization_id: str, machine_id: str) -> LiveMachine | None:
        return self.db.scalars(
            select(LiveMachine).where(
                LiveMachine.organization_id == organization_id,
                LiveMachine.machine_id == machine_id,
            )
        ).one_or_none()

    def machine_for_update(
        self, organization_id: str, machine_id: str
    ) -> LiveMachine | None:
        """The machine's row, locked until the transaction ends so two calls from one machine apply one after the other."""
        return self.db.scalars(
            select(LiveMachine)
            .where(
                LiveMachine.organization_id == organization_id,
                LiveMachine.machine_id == machine_id,
            )
            .with_for_update()
        ).one_or_none()

    def add_machine(
        self,
        organization_id: str,
        machine_id: str,
        person_id: str,
        at: datetime,
    ) -> LiveMachine:
        row = LiveMachine(
            id=new_id(),
            organization_id=organization_id,
            machine_id=machine_id,
            person_id=person_id,
            name=machine_id,
            os="",
            studio_version="",
            last_seen_at=at,
            last_seq=0,
            running_tasks=0,
            active_routines=0,
            online=False,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def machines(self, organization_id: str) -> list[LiveMachine]:
        return list(
            self.db.scalars(
                select(LiveMachine)
                .where(LiveMachine.organization_id == organization_id)
                .order_by(LiveMachine.last_seen_at.desc(), LiveMachine.id)
            )
        )

    def machines_by_id(
        self, organization_id: str, machine_ids: Collection[str]
    ) -> dict[str, LiveMachine]:
        if not machine_ids:
            return {}

        rows = self.db.scalars(
            select(LiveMachine).where(
                LiveMachine.organization_id == organization_id,
                LiveMachine.machine_id.in_(list(machine_ids)),
            )
        )

        return {row.machine_id: row for row in rows}

    def machine_projects(
        self, organization_id: str, machine_ids: Collection[str]
    ) -> dict[str, set[str]]:
        """machine id → the projects it published tasks or routines into."""
        found: dict[str, set[str]] = {m: set() for m in machine_ids}

        if not machine_ids:
            return found

        for model in (LiveTask, LiveRoutine):
            rows = self.db.execute(
                select(model.machine_id, model.project_id)
                .where(
                    model.organization_id == organization_id,
                    model.machine_id.in_(list(machine_ids)),
                )
                .distinct()
            )

            for machine_id, project_id in rows:
                found.setdefault(machine_id, set()).add(project_id)

        return found

    def organizations(self) -> list[str]:
        """Every organization with a machine or a task."""
        found = set(self.db.scalars(select(LiveMachine.organization_id).distinct()))
        found |= set(self.db.scalars(select(LiveTask.organization_id).distinct()))

        return sorted(found)

    def went_quiet(self, seen_before: datetime) -> list[LiveMachine]:
        """Machines announced online whose last call is older than `seen_before`."""
        return list(
            self.db.scalars(
                select(LiveMachine)
                .where(
                    LiveMachine.online.is_(True),
                    LiveMachine.last_seen_at < seen_before,
                )
                .with_for_update(skip_locked=True)
            )
        )

    def forget_machines(self, organization_id: str, seen_before: datetime) -> int:
        return affected(
            self.db,
            delete(LiveMachine).where(
                LiveMachine.organization_id == organization_id,
                LiveMachine.last_seen_at < seen_before,
            ),
        )

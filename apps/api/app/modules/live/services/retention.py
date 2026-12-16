"""The live module's two schedules: the sweep that announces machines going offline, and the prune that keeps the tables small."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.core.shared.clock import now
from app.modules.live.kinds import LiveJob
from app.modules.live.repositories import LiveStore
from app.modules.live.services.reads import ONLINE
from app.services.jobs.queue import LOWEST, SCHEDULED
from app.shared.db import Database

SWEEP_EVERY = timedelta(seconds=15)
PRUNE_EVERY = timedelta(hours=1)
TASK_DAYS = 30
EVENT_AGE = timedelta(minutes=10)
MACHINE_AGE = timedelta(days=90)


class OfflineSweep:
    """Every 15 seconds: each machine announced online whose last call is 90 seconds old or more is announced offline."""

    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        self.queue.enqueue_next(LiveJob.SWEEP, after, SCHEDULED)

    def run(self, moment: datetime | None = None) -> dict[str, int]:
        self.schedule()

        return {"offline": sweep(self.database, moment or now())}


def sweep(database: Database, moment: datetime) -> int:
    with database.session() as db:
        store = LiveStore(db)
        quiet = store.went_quiet(moment - ONLINE + timedelta(microseconds=1))

        for machine in quiet:
            machine.online = False
            store.record(
                machine.organization_id,
                "machine.offline",
                machine.machine_id,
                {
                    "machine_id": machine.machine_id,
                    "last_seen_at": machine.last_seen_at.isoformat(),
                    "at": moment.isoformat(),
                },
                moment,
                person_id=machine.person_id,
                machine_id=machine.machine_id,
            )

        return len(quiet)


class LivePrune:
    """Every hour: tasks with their stages and lines past the organization's retention (30 days unless its settings say otherwise), routine runs as old, stream events older than ten minutes, machines unseen for 90 days."""

    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = PRUNE_EVERY) -> None:
        self.queue.enqueue_next(LiveJob.PRUNE, after, LOWEST)

    def run(self, moment: datetime | None = None) -> dict[str, int]:
        self.schedule()

        return prune(self.database, moment or now())


def prune(database: Database, moment: datetime) -> dict[str, int]:
    counts = {"tasks": 0, "runs": 0, "events": 0, "machines": 0}

    with database.session() as db:
        store = LiveStore(db)

        for organization_id in store.organizations():
            days = store.retention_days(organization_id) or TASK_DAYS
            before = moment - timedelta(days=days)
            counts["tasks"] += store.forget_tasks(organization_id, before)
            counts["runs"] += store.forget_runs(organization_id, before)
            counts["machines"] += store.forget_machines(
                organization_id, moment - MACHINE_AGE
            )

        counts["events"] = store.forget_events(moment - EVENT_AGE)

    return counts

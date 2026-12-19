"""The agent sessions sweep: every minute, running sessions idle for `IDLE` are closed as done."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.modules.agents.kinds import AgentJob
from app.modules.agents.services.sessions import SessionsService
from app.services.jobs.queue import SCHEDULED
from app.shared.db import Database

SWEEP_EVERY = timedelta(minutes=1)


class SessionSweep:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        self.queue.enqueue_next(AgentJob.SWEEP, after, SCHEDULED)

    def run(self) -> dict[str, int]:
        self.schedule()

        with self.database.session() as db:
            expired = SessionsService(db).expire()

        return {"expired": expired}

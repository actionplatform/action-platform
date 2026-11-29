"""The daily retention sweep: finished jobs and their logs, and the code host's cached answers, older than the retention are deleted."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.core.db.database import Database
from app.core.shared.clock import now
from app.repositories.integrations.host_budget import forget_responses
from app.repositories.jobs import JobRetention
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import LOWEST

SWEEP_EVERY = timedelta(days=1)


class RetentionSweep:
    def __init__(self, database: Database, queue: Any, days: int) -> None:
        self.database = database
        self.queue = queue
        self.days = days

    def schedule(self, after: timedelta = SWEEP_EVERY) -> None:
        self.queue.enqueue_next(Kind.RETENTION_SWEEP, after, LOWEST)

    def run(self) -> dict[str, int]:
        self.schedule()
        before = now() - timedelta(days=self.days)

        with self.database.session() as s:
            jobs, lines = JobRetention(s).forget_done(before)
            responses = forget_responses(s, before)

        return {"jobs": jobs, "job_log": lines, "host_responses": responses}

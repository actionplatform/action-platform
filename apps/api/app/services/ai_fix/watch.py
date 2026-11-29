"""When a CI-mode run waiting on CI is checked again: every minute with the scheduled sync for the runs whose turn came, and at once when the code host delivers a CI event for the app."""

from __future__ import annotations

from typing import Any

from app.core.db.database import Database
from app.core.shared.clock import now
from app.repositories.ai_fix import AiFixRuns
from app.services.ai_fix.resume import queue_check
from app.services.jobs.queue import USER

CI_EVENTS = {"workflow_run", "check_suite", "check_run", "status", "Pipeline Hook"}


class AiFixWatch:
    def __init__(self, database: Database, queue: Any) -> None:
        self.database = database
        self.queue = queue

    def sweep(self) -> int:
        """Queue a check of each run waiting on CI whose next check came."""
        with self.database.session() as s:
            due = AiFixRuns(s).due(now())

            for row in due:
                s.expunge(row)

        for row in due:
            queue_check(self.queue, row)

        return len(due)

    def delivered(self, event: str, app_ids: list[str]) -> int:
        """A CI event reached `app_ids`: check their runs waiting on CI now."""
        if event not in CI_EVENTS or not app_ids:
            return 0

        with self.database.session() as s:
            waiting = AiFixRuns(s).waiting_of(app_ids)

            for row in waiting:
                s.expunge(row)

        for row in waiting:
            queue_check(self.queue, row, USER)

        return len(waiting)


__all__ = ["CI_EVENTS", "AiFixWatch"]

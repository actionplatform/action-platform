"""Instance health: database, migrations, workers and the caller's queue."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.db.database import Database
from app.core.shared.clock import now
from app.services.jobs import JobQueue
from app.services.jobs.workers import GROUPS, Workers, group_of, split


class InstanceHealth:
    def __init__(self, database: Database) -> None:
        self.database = database
        self.queue = JobQueue(database)
        self.workers = Workers(database)

    def probe(self) -> dict[str, Any]:
        """The open status: database, migrations, a live worker per group."""
        reachable = self._reachable()
        current = reachable and self._current()
        groups = self.workers.groups() if current else dict.fromkeys(GROUPS, False)
        ok = reachable and current and all(groups.values())

        return {
            "status": "ok" if ok else "unavailable",
            "database": reachable,
            "migrations": current,
            "workers": groups,
        }

    def detail(self, organization_id: str) -> dict[str, Any]:
        """The owner view: the queue of one organization, and whether a live worker takes each kind."""
        moment = now()
        live = {
            kind
            for row in self.workers.all()
            if Workers.alive(row, moment)
            for kind in split(row.kinds)
        }
        depth = self.queue.depth(organization_id)
        kinds = sorted(set(depth) | live)

        return {
            "queue": [
                {
                    "kind": kind,
                    "group": group_of(kind),
                    "queued": depth.get(kind, {}).get("queued", 0),
                    "running": depth.get(kind, {}).get("running", 0),
                    "oldest_queued_seconds": _age(
                        depth.get(kind, {}).get("oldest_queued"), moment
                    ),
                    "worker_running": kind in live,
                }
                for kind in kinds
            ],
        }

    def _reachable(self) -> bool:
        try:
            return self.database.reachable()
        except Exception:
            return False

    def _current(self) -> bool:
        try:
            return not self.database.behind()
        except Exception:
            return False


def _age(since: datetime | None, moment: datetime) -> int | None:
    return None if since is None else max(0, int((moment - since).total_seconds()))

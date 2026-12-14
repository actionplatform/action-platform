"""The event stream's reads: the events after a cursor, which tolerates ids that commit out of order."""

from __future__ import annotations

from collections.abc import Callable, Collection
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime
from time import monotonic

from app.core.db.models import Project
from app.modules.events.models import PlatformEvent
from app.modules.events.repositories import EventStore, install
from app.shared.db import DbSession

BATCH = 200
SETTLE_SECONDS = 10.0

Sessions = Callable[[], AbstractContextManager[DbSession]]


@dataclass
class Cursor:
    """`floor` is the id every event up to which was read; `seen` the ids read above it while a lower one may still commit."""

    floor: int
    seen: set[int] = field(default_factory=set)
    waiting_since: float | None = None

    def advance(self, ids: Collection[int], at: float) -> None:
        self.seen.update(ids)
        self._close_gaps()

        if not self.seen:
            self.waiting_since = None

            return

        if self.waiting_since is None:
            self.waiting_since = at

            return

        if at - self.waiting_since >= SETTLE_SECONDS:
            self.floor = min(self.seen) - 1
            self._close_gaps()
            self.waiting_since = at if self.seen else None

    def _close_gaps(self) -> None:
        while self.floor + 1 in self.seen:
            self.floor += 1
            self.seen.discard(self.floor)


class EventsService:
    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

    def latest(self, organization_ids: Collection[str]) -> int:
        with self.sessions() as db:
            return EventStore(db).latest(organization_ids)

    def after(
        self, cursor: Cursor, organization_ids: Collection[str]
    ) -> list[tuple[PlatformEvent, Project | None]]:
        """The events not read yet, oldest first; the cursor moves past them."""
        with self.sessions() as db:
            rows = [
                (event, project)
                for event, project in EventStore(db).after(
                    cursor.floor, organization_ids, BATCH
                )
                if event.id not in cursor.seen
            ]

        cursor.advance([event.id for event, _ in rows], monotonic())

        return rows

    def forget_before(self, before: datetime) -> int:
        """Events created before `before`, deleted; the count."""
        with self.sessions() as db:
            return EventStore(db).forget_before(before)


def watch_changes() -> None:
    """Record platform events from every database session of this process."""
    install()

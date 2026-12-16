"""`GET /live/stream`: replay from `Last-Event-ID`, then the events one in-process hub reads from `live_event`, each judged for the viewer before it is written.

The hub polls the table by id once a second, so several API workers serve streams without a broker; each worker runs its own hub and its own connection counts. `EventSource` is the seam a shared broker (Redis) would replace."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Collection
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from time import monotonic
from typing import Any, Protocol

from action_platform.core.access import ADMIN_ROLES
from app.core.errors import ServiceError
from app.core.shared.clock import now
from app.modules.live.models import LiveEvent
from app.modules.live.repositories import LiveStore
from app.modules.live.services.settings import SETTINGS_CHANGED
from app.modules.live.services.sharing import SharingMap
from app.modules.live.services.visibility import Level, Viewer
from app.shared.db import DbSession

Sessions = Callable[[], AbstractContextManager[DbSession]]

POLL_SECONDS = 1.0
PING_SECONDS = 15.0
OPEN_SECONDS = 600.0
REPLAY_EVENTS = 1000
REPLAY_WINDOW = timedelta(minutes=10)
BATCH = 500
RETRY_MS = 3000
PER_CALLER = 5
PER_ORGANIZATION = 200
MACHINE_EVENTS = ("machine.online", "machine.offline", "machine.heartbeat")


class TooManyStreams(ServiceError):
    status = 429
    code = "too_many_streams"


@dataclass(frozen=True)
class EventRow:
    id: int
    organization_id: str
    project_id: str | None
    person_id: str | None
    machine_id: str | None
    type: str
    payload: str
    at: datetime

    @classmethod
    def of(cls, row: LiveEvent) -> EventRow:
        return cls(
            row.id,
            row.organization_id,
            row.project_id,
            row.person_id,
            row.machine_id,
            row.type,
            row.payload,
            row.at,
        )


class EventSource(Protocol):
    def newest(self) -> int: ...

    def after(self, last_id: int, limit: int) -> list[EventRow]: ...


class TableSource:
    """Events read from `live_event`, by id."""

    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

    def newest(self) -> int:
        with self.sessions() as db:
            return LiveStore(db).newest_event()

    def after(self, last_id: int, limit: int) -> list[EventRow]:
        with self.sessions() as db:
            return [EventRow.of(r) for r in LiveStore(db).events_after(last_id, limit)]


class LiveHub:
    """One reader of the source per process, fanning every new event out to the open streams' queues."""

    def __init__(self, source: EventSource, poll: float = POLL_SECONDS) -> None:
        self.source = source
        self.poll = poll
        self.queues: set[asyncio.Queue[EventRow]] = set()
        self.last: int | None = None
        self.task: asyncio.Task[None] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None

    async def subscribe(self) -> tuple[asyncio.Queue[EventRow], int]:
        """A queue that gets every event after the returned id."""
        loop = asyncio.get_running_loop()

        if self.loop is not loop:
            self.loop, self.task, self.last = loop, None, None
            self.queues = set()

        if self.last is None:
            self.last = await asyncio.to_thread(self.source.newest)

        queue: asyncio.Queue[EventRow] = asyncio.Queue()
        self.queues.add(queue)

        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run())

        return queue, self.last

    def unsubscribe(self, queue: asyncio.Queue[EventRow]) -> None:
        self.queues.discard(queue)

    async def _run(self) -> None:
        while self.queues:
            await self.tick()
            await asyncio.sleep(self.poll)

        self.last = None

    async def tick(self) -> None:
        rows = await asyncio.to_thread(self.source.after, self.last or 0, BATCH)

        for row in rows:
            self.last = row.id

            for queue in list(self.queues):
                queue.put_nowait(row)


class Slots:
    """Open streams counted per caller and per organization in this process."""

    def __init__(
        self, per_caller: int = PER_CALLER, per_organization: int = PER_ORGANIZATION
    ) -> None:
        self.per_caller = per_caller
        self.per_organization = per_organization
        self.counts: dict[str, int] = {}
        self.lock = threading.Lock()

    def take(self, caller: str, organization_id: str) -> None:
        keys = (f"caller:{caller}", f"org:{organization_id}")

        with self.lock:
            if self.counts.get(keys[0], 0) >= self.per_caller:
                raise TooManyStreams(
                    f"at most {self.per_caller} live streams are open per token; close one first"
                )

            if self.counts.get(keys[1], 0) >= self.per_organization:
                raise TooManyStreams(
                    f"at most {self.per_organization} live streams are open per organization"
                )

            for key in keys:
                self.counts[key] = self.counts.get(key, 0) + 1

    def give(self, caller: str, organization_id: str) -> None:
        with self.lock:
            for key in (f"caller:{caller}", f"org:{organization_id}"):
                left = self.counts.get(key, 0) - 1

                if left > 0:
                    self.counts[key] = left
                else:
                    self.counts.pop(key, None)


class Verdict(StrEnum):
    SEND = "send"
    SKIP = "skip"
    CLOSE = "close"


@dataclass
class Watch:
    """One open stream: who watches, in which organization, and the projects it is limited to (none: every one)."""

    viewer: Viewer
    organization_id: str
    projects: set[str] | None = None
    closed: set[str] = field(default_factory=set)


def frame(row: EventRow) -> str:
    return f"id: {row.id}\nevent: {row.type}\ndata: {row.payload}\n\n"


RESET = "event: reset\ndata: {}\n\n"
PING = ": ping\n\n"


def _reaches(viewer: Viewer, shared: Any) -> bool:
    if shared is None:
        return False

    role = viewer.roles.get(shared.project.organization_id)

    if role is None:
        return False

    if role in ADMIN_ROLES:
        return True

    team = shared.project.team_id

    return team is not None and team in viewer.teams


class Judge:
    """Each event checked against the viewer with the settings as they are now."""

    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

    def judge(self, watch: Watch, rows: list[EventRow]) -> list[Verdict]:
        mine = [r for r in rows if r.organization_id == watch.organization_id]

        if not mine:
            return [Verdict.SKIP for _ in rows]

        with self.sessions() as db:
            store = LiveStore(db)
            machines = store.machine_projects(
                watch.organization_id,
                {
                    r.machine_id
                    for r in mine
                    if r.type in MACHINE_EVENTS and r.machine_id
                },
            )
            wanted = {r.project_id for r in mine if r.project_id} | {
                p for found in machines.values() for p in found
            }
            sharing = SharingMap.of_projects(store, wanted)

        return [self._one(watch, row, sharing, machines) for row in rows]

    def _one(
        self,
        watch: Watch,
        row: EventRow,
        sharing: SharingMap,
        machines: dict[str, set[str]],
    ) -> Verdict:
        if row.organization_id != watch.organization_id:
            return Verdict.SKIP

        if row.type == SETTINGS_CHANGED:
            return self._settings(watch, row, sharing)

        if row.type in MACHINE_EVENTS:
            return self._machine(watch, row, sharing, machines)

        if watch.projects is not None and row.project_id not in watch.projects:
            return Verdict.SKIP

        level = sharing.level(watch.viewer, row.project_id, row.person_id)

        if level is Level.NONE:
            return Verdict.SKIP

        if row.type == "task.log" and level is not Level.LOGS:
            return Verdict.SKIP

        return Verdict.SEND

    @staticmethod
    def _settings(watch: Watch, row: EventRow, sharing: SharingMap) -> Verdict:
        project_id = row.project_id or ""

        if watch.projects is not None and project_id not in watch.projects:
            return Verdict.SKIP

        if not _reaches(watch.viewer, sharing.shared.get(project_id)):
            return Verdict.SKIP

        enabled = bool(json.loads(row.payload or "{}").get("enabled"))

        if watch.projects is not None and not enabled:
            watch.projects.discard(project_id)
            watch.closed.add(project_id)

            if not watch.projects:
                return Verdict.CLOSE

        return Verdict.SEND

    @staticmethod
    def _machine(
        watch: Watch,
        row: EventRow,
        sharing: SharingMap,
        machines: dict[str, set[str]],
    ) -> Verdict:
        if row.person_id is not None and row.person_id == watch.viewer.person_id:
            return Verdict.SEND

        projects = machines.get(row.machine_id or "", set())

        if watch.projects is not None:
            projects = projects & watch.projects

        seen = any(
            sharing.level(watch.viewer, p, row.person_id) is not Level.NONE
            for p in projects
        )

        return Verdict.SEND if seen else Verdict.SKIP


class Replay:
    """Where a stream starts: the newest event without an id; the id given when what follows it is still kept and small enough; else a reset."""

    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

    def start(
        self, organization_ids: Collection[str], last_id: int | None
    ) -> int | None:
        """The id to read after, or None when the client must reload the snapshot."""
        with self.sessions() as db:
            store = LiveStore(db)

            if last_id is None:
                return store.latest_event(organization_ids)

            oldest = store.oldest_event()

            if oldest is not None and oldest > last_id + 1:
                return None

            if store.count_after(organization_ids, last_id) > REPLAY_EVENTS:
                return None

            first = store.first_event_after(organization_ids, last_id)

            if first is not None and first.at < now() - REPLAY_WINDOW:
                return None

            return last_id

    def rows(
        self, organization_ids: Collection[str], after: int, upto: int
    ) -> list[EventRow]:
        with self.sessions() as db:
            return [
                EventRow.of(r)
                for r in LiveStore(db).events_after(
                    after, REPLAY_EVENTS, organization_ids
                )
                if r.id <= upto
            ]


@dataclass
class Clock:
    ping: float = PING_SECONDS
    open: float = OPEN_SECONDS
    tick: float = POLL_SECONDS


class LiveStream:
    def __init__(
        self, sessions: Sessions, hub: LiveHub, clock: Clock | None = None
    ) -> None:
        self.sessions = sessions
        self.hub = hub
        self.judge = Judge(sessions)
        self.replay = Replay(sessions)
        self.clock = clock or Clock()

    async def start(self, watch: Watch, last_id: int | None) -> int | None:
        return await asyncio.to_thread(
            self.replay.start, [watch.organization_id], last_id
        )

    async def frames(
        self,
        watch: Watch,
        start: int | None,
        follow: bool,
        gone: Callable[[], Awaitable[bool]],
    ) -> AsyncIterator[str]:
        """The frames of one stream: a reset when `start` is None, else the replay, then (with `follow`) every new event the viewer may see, with a ping every 15 seconds."""
        yield f"retry: {RETRY_MS}\n\n"

        if start is None:
            yield RESET

            return

        queue: asyncio.Queue[EventRow] | None = None

        if follow:
            queue, upto = await self.hub.subscribe()
        else:
            upto = await asyncio.to_thread(self._newest, watch)

        try:
            backlog = await asyncio.to_thread(
                self.replay.rows, [watch.organization_id], start, upto
            )
            texts, closed = await self._send(watch, backlog)

            for text in texts:
                yield text

            if closed or queue is None:
                return

            last = max([start, *[r.id for r in backlog]])

            async for text in self._follow(watch, queue, last, gone):
                yield text
        finally:
            if queue is not None:
                self.hub.unsubscribe(queue)

    def _newest(self, watch: Watch) -> int:
        with self.sessions() as db:
            return LiveStore(db).latest_event([watch.organization_id])

    async def _send(self, watch: Watch, rows: list[EventRow]) -> tuple[list[str], bool]:
        """The frames to write for `rows`, and whether the stream ends after them."""
        if not rows:
            return [], False

        verdicts = await asyncio.to_thread(self.judge.judge, watch, rows)
        texts: list[str] = []

        for row, verdict in zip(rows, verdicts, strict=True):
            if verdict is Verdict.SKIP:
                continue

            texts.append(frame(row))

            if verdict is Verdict.CLOSE:
                return texts, True

        return texts, False

    async def _follow(
        self,
        watch: Watch,
        queue: asyncio.Queue[EventRow],
        last: int,
        gone: Callable[[], Awaitable[bool]],
    ) -> AsyncIterator[str]:
        opened = pinged = monotonic()

        while monotonic() - opened < self.clock.open:
            rows = drain(queue, last)

            if rows:
                last = rows[-1].id
                texts, closed = await self._send(watch, rows)

                for text in texts:
                    yield text

                if closed:
                    return

            if await gone():
                return

            if monotonic() - pinged >= self.clock.ping:
                pinged = monotonic()
                yield PING

            await asyncio.sleep(self.clock.tick)


def drain(queue: asyncio.Queue[EventRow], last: int) -> list[EventRow]:
    rows: list[EventRow] = []

    while not queue.empty():
        row = queue.get_nowait()

        if row.id > last:
            rows.append(row)

    return rows

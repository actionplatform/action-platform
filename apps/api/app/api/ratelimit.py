"""Rate limits and lockouts over shared counters: once the API is built they live in the database, so every worker and replica counts against the same limit and a restart keeps the count."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from app.core.db.counters import Counters, MemoryCounters

_shared: list[Counters] = [MemoryCounters()]


def use_counters(counters: Counters) -> None:
    _shared[0] = counters


def shared_counters() -> Counters:
    return _shared[0]


def _moment() -> float:
    return time.time()


def _at(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, timezone.utc).replace(tzinfo=None)


class _Windowed:
    def __init__(
        self, name: str, limit: int, window: float, counters: Counters | None
    ) -> None:
        self.name = name
        self.limit = limit
        self.window = window
        self.counters = counters

    @property
    def store(self) -> Counters:
        return self.counters if self.counters is not None else shared_counters()

    def _count(self, key: str, moment: float) -> int:
        start = int(moment // self.window * self.window)

        return self.store.hit(self.name, key, start, _at(start + self.window))


class RateLimiter(_Windowed):
    """At most `limit` hits per key in each fixed window of `window` seconds."""

    def __init__(
        self, name: str, limit: int, window: float, counters: Counters | None = None
    ) -> None:
        super().__init__(name, limit, window, counters)

    def allow(self, key: str) -> bool:
        return self._count(key, _moment()) <= self.limit

    def retry_after(self) -> float:
        """Seconds until the current window ends and the count starts over."""
        moment = _moment()

        return self.window - moment % self.window


class Lockout(_Windowed):
    """`limit` failures per key within one window of `window` seconds shut the key for `cooldown` seconds."""

    def __init__(
        self,
        name: str,
        limit: int,
        window: float,
        cooldown: float,
        counters: Counters | None = None,
    ) -> None:
        super().__init__(name, limit, window, counters)
        self.cooldown = cooldown

    def locked(self, key: str) -> bool:
        until = self.store.held_until(self.name, key)

        return until is not None and until > _at(_moment())

    def fail(self, key: str) -> None:
        moment = _moment()

        if self._count(key, moment) >= self.limit:
            self.store.hold(
                self.name, key, _at(moment) + timedelta(seconds=self.cooldown)
            )
            self.store.clear(self.name, key)

    def succeed(self, key: str) -> None:
        self.store.clear(self.name, key)

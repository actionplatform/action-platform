"""Counters keyed by name, key and window, for rate limits and lockouts: in the database so every worker and replica shares them, or in memory for one process."""

from __future__ import annotations

import itertools
import threading
from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.db.database import Database
from app.core.db.models.base import now
from app.core.db.models.ratelimit import RateLimitCounter

HELD = ":held"
SWEEP_EVERY = 500
MEMORY_KEYS = 10000


class Counters(Protocol):
    def hit(self, name: str, key: str, window_start: int, expires_at: datetime) -> int:
        """Count one more hit in the window and answer the hits it holds now."""
        ...

    def clear(self, name: str, key: str) -> None: ...

    def hold(self, name: str, key: str, until: datetime) -> None: ...

    def held_until(self, name: str, key: str) -> datetime | None:
        """When the last hold on `key` ends, past or not, or None when it was never held."""
        ...


class MemoryCounters:
    def __init__(self) -> None:
        self.hits: dict[tuple[str, str, int], tuple[int, datetime]] = {}
        self.holds: dict[tuple[str, str], datetime] = {}
        self.lock = threading.Lock()

    def hit(self, name: str, key: str, window_start: int, expires_at: datetime) -> int:
        with self.lock:
            hits, _ = self.hits.get((name, key, window_start), (0, expires_at))
            self.hits[(name, key, window_start)] = (hits + 1, expires_at)

            if len(self.hits) > MEMORY_KEYS:
                self._sweep(now())

            return hits + 1

    def clear(self, name: str, key: str) -> None:
        with self.lock:
            for stale in [k for k in self.hits if k[0] == name and k[1] == key]:
                self.hits.pop(stale, None)

    def hold(self, name: str, key: str, until: datetime) -> None:
        with self.lock:
            self.holds[(name, key)] = until

    def held_until(self, name: str, key: str) -> datetime | None:
        with self.lock:
            return self.holds.get((name, key))

    def _sweep(self, moment: datetime) -> None:
        for stale in [k for k, (_, expires) in self.hits.items() if expires <= moment]:
            self.hits.pop(stale, None)

        for ended in [k for k, until in self.holds.items() if until <= moment]:
            self.holds.pop(ended, None)


class DatabaseCounters:
    def __init__(self, database: Database) -> None:
        self.database = database
        self.calls = itertools.count(1)

    def hit(self, name: str, key: str, window_start: int, expires_at: datetime) -> int:
        with self.database.session() as session:
            hits = self._increment(session, name, key, window_start, expires_at)
            session.execute(
                delete(RateLimitCounter).where(
                    RateLimitCounter.name == name,
                    RateLimitCounter.key == key,
                    RateLimitCounter.window_start < window_start,
                )
            )

            if next(self.calls) % SWEEP_EVERY == 0:
                session.execute(
                    delete(RateLimitCounter).where(RateLimitCounter.expires_at <= now())
                )

            return hits

    def clear(self, name: str, key: str) -> None:
        kept = (RateLimitCounter.name == name, RateLimitCounter.key == key)

        with self.database.session() as session:
            if (
                session.scalar(select(RateLimitCounter.hits).where(*kept).limit(1))
                is None
            ):
                return

            session.execute(delete(RateLimitCounter).where(*kept))

    def hold(self, name: str, key: str, until: datetime) -> None:
        with self.database.session() as session:
            row = session.get(RateLimitCounter, (name + HELD, key, 0))

            if row is None:
                session.add(
                    RateLimitCounter(
                        name=name + HELD,
                        key=key,
                        window_start=0,
                        hits=0,
                        expires_at=until,
                    )
                )
            else:
                row.expires_at = until

    def held_until(self, name: str, key: str) -> datetime | None:
        with self.database.session() as session:
            until = session.scalar(
                select(RateLimitCounter.expires_at).where(
                    RateLimitCounter.name == name + HELD,
                    RateLimitCounter.key == key,
                    RateLimitCounter.window_start == 0,
                )
            )

        return until

    def _increment(
        self,
        session: Session,
        name: str,
        key: str,
        window_start: int,
        expires_at: datetime,
    ) -> int:
        """One statement adds the hit, so two workers counting at once never lose one."""
        values = {
            "name": name,
            "key": key,
            "window_start": window_start,
            "hits": 1,
            "expires_at": expires_at,
        }
        column = RateLimitCounter.__table__.c.hits

        if self.database.dialect == "mysql":
            session.execute(
                mysql_insert(RateLimitCounter)
                .values(**values)
                .on_duplicate_key_update(hits=column + 1)
            )

            return int(
                session.scalar(
                    select(RateLimitCounter.hits).where(
                        RateLimitCounter.name == name,
                        RateLimitCounter.key == key,
                        RateLimitCounter.window_start == window_start,
                    )
                )
                or 0
            )

        insert = (
            postgresql_insert
            if self.database.dialect == "postgresql"
            else sqlite_insert
        )
        statement = (
            insert(RateLimitCounter)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["name", "key", "window_start"],
                set_={"hits": column + 1},
            )
            .returning(RateLimitCounter.hits)
        )

        return int(session.scalar(statement) or 0)

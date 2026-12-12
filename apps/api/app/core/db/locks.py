"""Named locks held across threads, workers and hosts sharing the database: PostgreSQL advisory locks, MySQL GET_LOCK, a process lock elsewhere."""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from sqlalchemy import Integer, Select, cast, func, select

from app.core.db.database import Database

NAMESPACE = 7_788_002
log = logging.getLogger(__name__)

_local: dict[str, threading.Lock] = {}
_guard = threading.Lock()


class NamedLocks:
    def __init__(self, database: Database) -> None:
        self.database = database

    @contextmanager
    def hold(self, keys: list[str]) -> Iterator[bool]:
        """Yield True while every key is held by this caller, False when another holder has any of them."""
        dialect = self.database.dialect

        if dialect == "postgresql":
            with self._postgres(keys) as held:
                yield held
        elif dialect == "mysql":
            with self._mysql(keys) as held:
                yield held
        else:
            with self._process(keys) as held:
                yield held

    @contextmanager
    def _postgres(self, keys: list[str]) -> Iterator[bool]:
        with (
            self.database.lock_engine.connect() as connection,
            connection.begin(),
        ):
            held = all(connection.scalar(try_advisory_lock(key)) for key in keys)

            yield held

    @contextmanager
    def _mysql(self, keys: list[str]) -> Iterator[bool]:
        with self.database.lock_engine.connect() as connection, ExitStack() as stack:
            for key in keys:
                name = f"ap:{hashlib.sha1(key.encode()).hexdigest()}"

                if not connection.scalar(get_lock(name)):
                    yield False
                    return

                stack.callback(_release_mysql, connection, name)

            yield True

    @contextmanager
    def _process(self, keys: list[str]) -> Iterator[bool]:
        with ExitStack() as stack:
            for key in keys:
                with _guard:
                    lock = _local.setdefault(key, threading.Lock())

                if not lock.acquire(blocking=False):
                    yield False
                    return

                stack.callback(lock.release)

            yield True


def try_advisory_lock(key: str) -> Select[tuple[bool]]:
    return select(
        func.pg_try_advisory_xact_lock(cast(NAMESPACE, Integer), func.hashtext(key))
    )


def get_lock(name: str) -> Select[tuple[int]]:
    return select(func.get_lock(name, 0))


def release_lock(name: str) -> Select[tuple[int]]:
    return select(func.release_lock(name))


def _release_mysql(connection: Any, name: str) -> None:
    try:
        connection.scalar(release_lock(name))
    except Exception:
        log.warning("job lock %s not released", name, exc_info=True)
        connection.invalidate()

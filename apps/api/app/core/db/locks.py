"""Named locks held across threads, workers and hosts sharing the database: PostgreSQL advisory locks, MySQL GET_LOCK, a process lock elsewhere."""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from sqlalchemy import text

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
            self.database.engine.connect() as connection,
            connection.begin(),
        ):
            held = all(
                connection.scalar(
                    text(
                        "SELECT pg_try_advisory_xact_lock(CAST(:ns AS integer), hashtext(:key))"
                    ),
                    {"ns": NAMESPACE, "key": key},
                )
                for key in keys
            )

            yield held

    @contextmanager
    def _mysql(self, keys: list[str]) -> Iterator[bool]:
        with self.database.engine.connect() as connection, ExitStack() as stack:
            for key in keys:
                name = f"ap:{hashlib.sha1(key.encode()).hexdigest()}"

                if not connection.scalar(
                    text("SELECT GET_LOCK(:key, 0)"), {"key": name}
                ):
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


def _release_mysql(connection: Any, name: str) -> None:
    try:
        connection.scalar(text("SELECT RELEASE_LOCK(:key)"), {"key": name})
    except Exception:
        log.warning("job lock %s not released", name, exc_info=True)
        connection.invalidate()

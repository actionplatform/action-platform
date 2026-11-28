"""Locks a job holds while it runs, one per resource it uses — the app's clone, its protection, its security scan, a deployment to one scope — across threads, workers and hosts sharing the database."""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Iterable, Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from sqlalchemy import text

from app.core.db.database import Database

NAMESPACE = 7_788_002
WORKSPACE = "workspace"
PROTECTION = "protection"
DEPLOY = "deploy"
SECURITY = "security"
log = logging.getLogger(__name__)

_local: dict[str, threading.Lock] = {}
_guard = threading.Lock()


class Busy(Exception):
    """A lock the job needs is held by another job: the job goes back to the queue."""


def scope_of(payload: dict[str, Any]) -> str:
    body = payload.get("body") if isinstance(payload.get("body"), dict) else {}

    return str(body.get("scope") or body.get("stage") or "")


def keys_of(
    names: Iterable[str], app_id: str | None, payload: dict[str, Any]
) -> list[str]:
    """The lock keys of a job of the app whose kind declared `names`; a job with no app holds none."""
    if not app_id:
        return []

    return sorted(
        {
            f"{DEPLOY}:{app_id}:{scope_of(payload)}"
            if name == DEPLOY
            else f"{name}:{app_id}"
            for name in names
        }
    )


class JobLocks:
    def __init__(self, database: Database) -> None:
        self.database = database

    @contextmanager
    def hold(self, keys: Iterable[str]) -> Iterator[bool]:
        """Yield True while every key is held by this caller, False when another job holds any of them; no keys is always True."""
        wanted = sorted(set(keys))

        if not wanted:
            yield True
            return

        dialect = self.database.dialect

        if dialect == "postgresql":
            with self._postgres(wanted) as held:
                yield held
        elif dialect == "mysql":
            with self._mysql(wanted) as held:
                yield held
        else:
            with self._process(wanted) as held:
                yield held

    @contextmanager
    def require(self, keys: Iterable[str]) -> Iterator[None]:
        """Hold every key or raise `Busy`."""
        with self.hold(keys) as held:
            if not held:
                raise Busy(", ".join(sorted(set(keys))))

            yield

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

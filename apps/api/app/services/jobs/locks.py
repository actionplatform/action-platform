"""Locks a job holds while it runs, one per resource it uses — the app's clone, its protection, its security scan, a deployment to one scope — across threads, workers and hosts sharing the database."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from app.core.db.database import Database
from app.core.db.locks import NamedLocks

WORKSPACE = "workspace"
PROTECTION = "protection"
DEPLOY = "deploy"
SECURITY = "security"
STACK = "stack"
log = logging.getLogger(__name__)


class Busy(Exception):
    """A lock the job needs is held by another job: the job goes back to the queue."""


def scope_of(payload: dict[str, Any]) -> str:
    body = found if isinstance(found := payload.get("body"), dict) else {}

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


def stack_keys(keys: Iterable[str]) -> list[str]:
    """The deploy lock keys of the stacks the targets of a deploy name, whatever app or scope deploys them."""
    return sorted({f"{STACK}:{key}" for key in keys})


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

        with NamedLocks(self.database).hold(wanted) as held:
            yield held

    @contextmanager
    def require(self, keys: Iterable[str]) -> Iterator[None]:
        """Hold every key or raise `Busy`."""
        with self.hold(keys) as held:
            if not held:
                raise Busy(", ".join(sorted(set(keys))))

            yield

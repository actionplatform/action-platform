"""Where a dispatched deploy keeps the run it started, so that a process that dies while following it leaves the run to another to follow.

`journal(j)` sets the journal for the block: the hosted worker stores each target's run on its job and stops following on shutdown; the CLI sets none and a deploy follows its run to the end."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Protocol


class Suspended(Exception):
    """The process is shutting down while a run is followed: the run goes on and is followed again from the journal."""


class Journal(Protocol):
    def known(self, target: str) -> dict[str, Any] | None:
        """The run stored for `target`, when one was started."""

    def started(self, target: str, run: dict[str, Any]) -> None:
        """Store the run of `target`: what `known` gives back."""

    def wait(self, seconds: float) -> bool:
        """Sleep up to `seconds`; True when the process is shutting down."""


_journal: ContextVar[Journal | None] = ContextVar(
    "action_platform_dispatch_journal", default=None
)


@contextmanager
def journal(j: Journal | None) -> Iterator[None]:
    token = _journal.set(j)

    try:
        yield
    finally:
        _journal.reset(token)


def current() -> Journal | None:
    return _journal.get()


def pause(seconds: float) -> None:
    """Sleep between two polls of a run; raise `Suspended` when the process is shutting down."""
    j = _journal.get()

    if j is None:
        time.sleep(seconds)
        return

    if j.wait(seconds):
        raise Suspended("shutting down while a run is followed")

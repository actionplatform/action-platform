"""The apps whose deployment entered a shipped status, handed over once the session that wrote it commits."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import event, inspect

from app.core.db.models import Deployment
from app.core.db.models.deployments import SHIPPED_STATUSES

KEY = "ap_shipped_apps"


def shipped_apps(session: Any) -> set[str]:
    """The apps whose deployment entered a shipped status in what `session` is flushing."""
    found = set()

    for row in [*session.new, *session.dirty]:
        if (
            not isinstance(row, Deployment)
            or row.status not in SHIPPED_STATUSES
            or not row.stage
        ):
            continue

        if row in session.new or inspect(row).attrs.status.history.has_changes():
            found.add(row.app_id)

    return found


def on_shipped(sessions: Any, handle: Callable[[set[str]], None]) -> None:
    """Call `handle` with the shipped apps of every commit made through `sessions`."""

    def collect(session: Any, _: Any) -> None:
        found = shipped_apps(session)

        if found:
            session.info.setdefault(KEY, set()).update(found)

    def committed(session: Any) -> None:
        found = session.info.pop(KEY, None)

        if found:
            handle(found)

    def rolled_back(session: Any) -> None:
        session.info.pop(KEY, None)

    event.listen(sessions, "after_flush", collect)
    event.listen(sessions, "after_commit", committed)
    event.listen(sessions, "after_rollback", rolled_back)

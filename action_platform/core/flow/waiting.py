"""How a check that is not green is told: its name, its state and, when the host gave a start time, how long it has been in that state."""

from __future__ import annotations

from datetime import datetime, timezone

WORDS = {
    "queued": "queued",
    "running": "running",
    "failure": "failed",
}


def elapsed(since: datetime, now: datetime | None = None) -> str:
    seconds = max(
        0, int(((now or datetime.now(timezone.utc)) - _utc(since)).total_seconds())
    )

    if seconds < 60:
        return f"{seconds} s"

    if seconds < 3600:
        return f"{seconds // 60} min"

    hours, rest = divmod(seconds, 3600)

    return f"{hours} h {rest // 60} min" if rest // 60 else f"{hours} h"


def describe(
    name: str, status: str, since: datetime | None, now: datetime | None = None
) -> str:
    word = WORDS.get(status, status)

    if since is None or status == "failure":
        return f"{name} {word}"

    return f"{name} {word} for {elapsed(since, now)}"


def _utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)

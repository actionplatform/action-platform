"""What a deployed app says about itself: its logs, traces, alerts and metrics, read through the driver its deploy target resolves, in one shape whatever answers.

Every read is bounded: a window of at most `MAX_SINCE_MINUTES` back and at most `MAX_LIMIT` items per call; a tail polls with `after`, the newest timestamp it already has."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from action_platform.core.exception import ActionPlatformError

SIGNALS = ("logs", "traces", "alerts", "metrics")
METRICS = ("cpu", "memory", "requests", "errors", "latency")
DEFAULT_SINCE_MINUTES = 60
MAX_SINCE_MINUTES = 24 * 60
DEFAULT_LIMIT = 100
MAX_LIMIT = 500
NO_SOURCE = "no observability source for this app"


class ObserveError(ActionPlatformError):
    """A signal the platform does not read, or a query out of bounds."""


class NoObserveSource(ObserveError):
    """No target serving the scope resolves a driver for the signal."""

    def __init__(self) -> None:
        super().__init__(NO_SOURCE)


@dataclass(frozen=True)
class ObserveQuery:
    """One read: the last `since_minutes`, newer than `after` (epoch milliseconds) when tailing, matching `filter`, at most `limit` items."""

    since_minutes: int = DEFAULT_SINCE_MINUTES
    limit: int = DEFAULT_LIMIT
    filter: str | None = None
    after: int | None = None
    metric: str | None = None

    @classmethod
    def bounded(
        cls,
        since_minutes: int | None = None,
        limit: int | None = None,
        filter: str | None = None,
        after: int | None = None,
        metric: str | None = None,
    ) -> ObserveQuery:
        """The query clamped to the platform's limits: 1 to `MAX_SINCE_MINUTES` minutes, 1 to `MAX_LIMIT` items."""
        since = since_minutes or DEFAULT_SINCE_MINUTES
        count = limit or DEFAULT_LIMIT

        return cls(
            since_minutes=max(1, min(since, MAX_SINCE_MINUTES)),
            limit=max(1, min(count, MAX_LIMIT)),
            filter=(filter or "").strip() or None,
            after=after if after and after > 0 else None,
            metric=(metric or "").strip() or None,
        )


@dataclass(frozen=True)
class LogLine:
    timestamp: int
    message: str
    stream: str = ""


@dataclass(frozen=True)
class TraceSummary:
    id: str
    name: str
    started_at: int
    duration_ms: float | None = None
    status: str = ""


@dataclass(frozen=True)
class Alert:
    name: str
    state: str
    reason: str = ""
    updated_at: int | None = None


@dataclass(frozen=True)
class MetricPoint:
    timestamp: int
    value: float


@dataclass(frozen=True)
class MetricSeries:
    """One metric over the window: `name` (one of `METRICS`), its `unit` and the points, oldest first."""

    name: str
    unit: str = ""
    points: list[MetricPoint] = field(default_factory=list)


@dataclass
class Observation:
    """One target's answer for one scope: the items, newest last for logs."""

    target: str
    scope: str
    signal: str
    items: list[Any] = field(default_factory=list)


def signal_of(name: str) -> str:
    if name not in SIGNALS:
        raise ObserveError(f"unknown signal {name!r}: one of {', '.join(SIGNALS)}")

    return name


def metric_of(name: str | None) -> str:
    if name not in METRICS:
        raise ObserveError(f"unknown metric {name!r}: one of {', '.join(METRICS)}")

    return name

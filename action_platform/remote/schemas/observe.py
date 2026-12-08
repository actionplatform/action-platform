"""The logs, traces, alerts or metrics of an app in one scope, as the platform reads them."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open


class ObservationView(Open):
    target: str
    scope: str
    items: list[dict[str, Any]] = []


class ObserveLimits(Open):
    since_minutes: int
    limit: int


class ObserveView(Open):
    signal: str
    scope: str
    available: bool
    detail: str | None = None
    observations: list[ObservationView] = []
    limits: ObserveLimits


class MetricPoint(Open):
    timestamp: int
    value: float


class MetricSeries(Open):
    """One metric of one target over the window: its points, oldest first."""

    target: str
    name: str
    unit: str = ""
    points: list[MetricPoint] = []


class MetricsView(Open):
    scope: str
    metric: str
    available: bool
    detail: str | None = None
    series: list[MetricSeries] = []
    limits: ObserveLimits

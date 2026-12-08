"""The logs, traces or alerts of an app in one scope, as the platform reads them."""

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

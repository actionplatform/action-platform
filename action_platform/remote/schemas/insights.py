"""The management insights of an organization or one project: overview, delivery or risk for a period."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class Insights(Open):
    scope: str
    project_id: str | None = None
    section: str
    period: int
    start: UtcDateTime
    end: UtcDateTime
    previous_start: UtcDateTime
    collecting_since: UtcDateTime | None = None
    collecting: list[str] = []
    overview: dict[str, Any] | None = None
    delivery: dict[str, Any] | None = None
    risk: dict[str, Any] | None = None

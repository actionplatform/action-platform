"""App › Observe: the logs, traces, alerts and metrics of what an app runs, in one shape whatever reads them."""

from typing import Any, Literal

from pydantic import BaseModel

Signal = Literal["logs", "traces", "alerts", "metrics"]


class ObservationView(BaseModel):
    target: str
    scope: str
    items: list[dict[str, Any]]


class ObserveLimits(BaseModel):
    since_minutes: int
    limit: int


class ObserveView(BaseModel):
    signal: Signal
    scope: str
    available: bool
    detail: str | None = None
    observations: list[ObservationView]
    limits: ObserveLimits

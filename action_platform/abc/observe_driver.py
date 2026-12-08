"""ObserveDriver ABC — what a deployed target says about itself, as the platform reads it.

A deploy target returns one from `DeployTarget.observer(ctx)`, resolved from what the deploy already knows (its account, its resource names). `signals` names what it reads; a signal it does not read is never asked."""

from __future__ import annotations

from abc import ABC

from action_platform.core.observe import (
    Alert,
    LogLine,
    MetricSeries,
    ObserveQuery,
    TraceSummary,
)


class ObserveDriver(ABC):
    """ObserveDriver"""

    signals: frozenset[str] = frozenset()

    def logs(self, query: ObserveQuery) -> list[LogLine]:
        raise NotImplementedError("logs")

    def traces(self, query: ObserveQuery) -> list[TraceSummary]:
        raise NotImplementedError("traces")

    def alerts(self, query: ObserveQuery) -> list[Alert]:
        raise NotImplementedError("alerts")

    def metrics(self, query: ObserveQuery) -> list[MetricSeries]:
        raise NotImplementedError("metrics")

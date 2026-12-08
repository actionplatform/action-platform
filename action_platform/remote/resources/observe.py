"""The logs, traces, alerts and metrics of an app in one scope."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import MetricSeries, MetricsView, ObserveView


class ObserveAPI(Resource):
    def observe(
        self,
        project: str,
        app: str,
        signal: str,
        scope: str,
        since: int | None = None,
        limit: int | None = None,
        filter: str | None = None,
        after: int | None = None,
        organization: str | None = None,
        metric: str | None = None,
    ) -> ObserveView:
        return _as(
            ObserveView,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/observe/{signal}",
                None,
                organization,
                scope=scope,
                since=str(since) if since else None,
                limit=str(limit) if limit else None,
                filter=filter,
                after=str(after) if after else None,
                metric=metric,
            ),
        )

    def metrics(
        self,
        project: str,
        app: str,
        scope: str,
        metric: str,
        since: int | None = None,
        organization: str | None = None,
    ) -> MetricsView:
        """`metric` of the app in `scope` as one series per target and name."""
        found = self.observe(
            project,
            app,
            "metrics",
            scope,
            since,
            None,
            None,
            None,
            organization,
            metric,
        )

        return MetricsView(
            scope=found.scope,
            metric=metric,
            available=found.available,
            detail=found.detail,
            series=[
                _as(MetricSeries, {**item, "target": observation.target})
                for observation in found.observations
                for item in observation.items
            ],
            limits=found.limits,
        )

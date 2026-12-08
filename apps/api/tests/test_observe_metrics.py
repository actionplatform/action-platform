from __future__ import annotations

import unittest

from action_platform.core.observe import (
    MetricPoint,
    MetricSeries,
    NoObserveSource,
    Observation,
)
from tests.test_access import GateCase, TestClient

BASE = "/api/v1/projects/p1/apps/a1/observe/metrics"


class Deployments:
    def __init__(self, found: list[Observation] | None) -> None:
        self.found = found
        self.calls: list[tuple] = []

    def observe(self, id, signal, query, scope):
        self.calls.append((id, signal, query, scope))

        if self.found is None:
            raise NoObserveSource()

        return self.found


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ObserveMetricsTest(GateCase):
    def setUp(self):
        from app.api.dependencies.services import get_deployments_of

        super().setUp()
        self.registry_id = self.register()
        self.deployments = Deployments(None)
        self.app.dependency_overrides[get_deployments_of] = lambda: (
            lambda registry_id: self.deployments
        )
        self.addCleanup(self.app.dependency_overrides.clear)

    def get(self, query: str):
        return self.client.get(f"{BASE}?{query}", headers=self.h())

    def test_an_app_nothing_reads_says_so(self):
        res = self.get("scope=prod&metric=cpu")

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertFalse(body["available"])
        self.assertEqual(body["detail"], "no observability source for this app")
        self.assertEqual(body["observations"], [])

    def test_the_series_come_back_with_their_points(self):
        self.deployments.found = [
            Observation(
                "api",
                "prod",
                "metrics",
                [MetricSeries("cpu", "percent", [MetricPoint(5, 1.5)])],
            )
        ]

        body = self.get("scope=prod&metric=cpu&since=30").json()

        self.assertTrue(body["available"])
        self.assertEqual(
            body["observations"][0]["items"],
            [
                {
                    "name": "cpu",
                    "unit": "percent",
                    "points": [{"timestamp": 5, "value": 1.5}],
                }
            ],
        )
        id, signal, query, scope = self.deployments.calls[0]
        self.assertEqual(
            (id, signal, scope, query.metric, query.since_minutes),
            (self.registry_id, "metrics", "prod", "cpu", 30),
        )

    def test_a_missing_or_unknown_metric_is_refused(self):
        self.assertEqual(self.get("scope=prod").status_code, 422)
        self.assertEqual(self.get("scope=prod&metric=disk").status_code, 422)
        self.assertEqual(self.deployments.calls, [])

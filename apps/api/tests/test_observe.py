from __future__ import annotations

import unittest

from action_platform.core.observe import (
    MAX_LIMIT,
    MAX_SINCE_MINUTES,
    LogLine,
    NoObserveSource,
    Observation,
)
from tests.test_access import GateCase, TestClient

BASE = "/api/v1/projects/p1/apps/a1/observe"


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
class ObserveTest(GateCase):
    def setUp(self):
        from app.api.dependencies.services import get_deployments_of

        super().setUp()
        self.registry_id = self.register()
        self.deployments = Deployments(None)
        self.app.dependency_overrides[get_deployments_of] = lambda: (
            lambda registry_id: self.deployments
        )
        self.addCleanup(self.app.dependency_overrides.clear)

    def get(self, path: str):
        return self.client.get(f"{BASE}/{path}", headers=self.h())

    def test_an_app_nothing_reads_says_so(self):
        res = self.get("logs?scope=prod")

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertFalse(body["available"])
        self.assertEqual(body["detail"], "no observability source for this app")
        self.assertEqual(body["observations"], [])

    def test_the_lines_come_back_without_naming_what_read_them(self):
        self.deployments.found = [
            Observation("api", "prod", "logs", [LogLine(timestamp=5, message="up")])
        ]

        body = self.get("logs?scope=prod&filter=up").json()

        self.assertTrue(body["available"])
        self.assertEqual(
            body["observations"],
            [
                {
                    "target": "api",
                    "scope": "prod",
                    "items": [{"timestamp": 5, "message": "up", "stream": ""}],
                }
            ],
        )
        id, signal, query, scope = self.deployments.calls[0]
        self.assertEqual(
            (id, signal, scope, query.filter), (self.registry_id, "logs", "prod", "up")
        )

    def test_the_window_and_the_count_are_capped_server_side(self):
        body = self.get("alerts?scope=prod&since=999999&limit=999999").json()

        self.assertEqual(
            body["limits"], {"since_minutes": MAX_SINCE_MINUTES, "limit": MAX_LIMIT}
        )
        query = self.deployments.calls[0][2]
        self.assertEqual(
            (query.since_minutes, query.limit), (MAX_SINCE_MINUTES, MAX_LIMIT)
        )

    def test_a_tail_passes_its_cursor(self):
        self.get("logs?scope=prod&after=1700000000000")

        self.assertEqual(self.deployments.calls[0][2].after, 1700000000000)

    def test_an_unknown_signal_is_refused(self):
        self.assertEqual(self.get("metrics?scope=prod").status_code, 422)

    def test_the_scope_is_required(self):
        self.assertEqual(self.get("traces").status_code, 422)

    def test_an_app_of_another_project_is_not_found(self):
        res = self.client.get(
            "/api/v1/projects/nope/apps/a1/observe/logs?scope=prod", headers=self.h()
        )

        self.assertEqual(res.status_code, 404)

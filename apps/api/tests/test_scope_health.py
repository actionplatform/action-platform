from __future__ import annotations

import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from action_platform.core.security.destination import (
    NetworkPolicy,
    guard_networks,
    network_policy,
)
from app.services.jobs.kinds import Kind
from app.services.scopes.health import (
    DEGRADED,
    DOWN,
    HEALTHY,
    SLOW_MS,
    UNKNOWN,
    HealthSweep,
    Probe,
    probe,
    state_of,
)
from tests.roles import MANAGERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

APP = "/api/v1/projects/p1/apps/a1"
SCOPES = f"{APP}/scopes"


class Answers(BaseHTTPRequestHandler):
    def do_GET(self):
        code = int(self.path.strip("/") or 200)
        self.send_response(code)
        self.end_headers()

    def log_message(self, *args):
        return


class StateMappingTest(unittest.TestCase):
    def test_no_answer_and_server_errors_are_down(self):
        self.assertEqual(state_of(None, None), DOWN)
        self.assertEqual(state_of(500, 20), DOWN)
        self.assertEqual(state_of(503, 20), DOWN)

    def test_client_errors_and_slow_answers_are_degraded(self):
        self.assertEqual(state_of(404, 20), DEGRADED)
        self.assertEqual(state_of(401, 20), DEGRADED)
        self.assertEqual(state_of(200, SLOW_MS + 1), DEGRADED)

    def test_a_fast_success_is_healthy(self):
        self.assertEqual(state_of(200, 20), HEALTHY)
        self.assertEqual(state_of(204, SLOW_MS), HEALTHY)
        self.assertEqual(state_of(304, 20), HEALTHY)


class ProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = network_policy()
        guard_networks(NetworkPolicy())
        cls.server = HTTPServer(("127.0.0.1", 0), Answers)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        guard_networks(cls.policy)

    def test_a_200_is_healthy_with_its_latency(self):
        found = probe(f"{self.url}/200")

        self.assertEqual(found.state, HEALTHY)
        self.assertEqual(found.status_code, 200)
        self.assertIsNotNone(found.latency_ms)

    def test_a_404_is_degraded(self):
        found = probe(f"{self.url}/404")

        self.assertEqual((found.state, found.status_code), (DEGRADED, 404))
        self.assertEqual(found.detail, "answered 404")

    def test_a_503_is_down(self):
        found = probe(f"{self.url}/503")

        self.assertEqual((found.state, found.status_code), (DOWN, 503))

    def test_a_closed_port_is_down_without_a_status(self):
        found = probe("http://127.0.0.1:1/")

        self.assertEqual(found.state, DOWN)
        self.assertIsNone(found.status_code)
        self.assertTrue(found.detail)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ScopeHealthTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id, {"project": {"name": "demo"}}
        )

        for name in ("dev", "prod"):
            made = self.client.post(
                SCOPES, json={"name": name, "criticality": "low"}, headers=self.h()
            )
            assert made.status_code == 201, made.text

    def health(self) -> dict[str, dict]:
        res = self.client.get(f"{SCOPES}/health", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return {row["name"]: row for row in res.json()["items"]}

    def declare(self, name: str, url: str | None):
        return self.client.put(
            f"{SCOPES}/{name}/health-check", json={"url": url}, headers=self.h()
        )

    def sweep(self, answers: dict[str, Probe]) -> dict[str, int]:
        from app.services.jobs import JobQueue

        return HealthSweep(
            self.app.state.db,
            JobQueue(self.app.state.db),
            lambda url: answers[url],
        ).run()

    def test_a_scope_without_a_check_is_unknown(self):
        found = self.health()

        self.assertEqual(set(found), {"dev", "prod"})
        self.assertEqual(found["dev"]["state"], UNKNOWN)
        self.assertFalse(found["dev"]["configured"])
        self.assertIsNone(found["dev"]["checked_at"])

    def test_a_declared_check_is_unknown_until_the_first_probe(self):
        self.assertEqual(
            self.declare("prod", "https://api.example.com/health").status_code, 200
        )

        found = self.health()["prod"]
        self.assertTrue(found["configured"])
        self.assertEqual(found["url"], "https://api.example.com/health")
        self.assertEqual(found["state"], UNKNOWN)
        self.assertIsNone(found["checked_at"])

    def test_the_sweep_stores_the_latest_result_per_scope(self):
        self.declare("prod", "https://api.example.com/health")
        self.declare("dev", "https://dev.example.com/health")
        done = self.sweep(
            {
                "https://api.example.com/health": Probe(HEALTHY, 200, 42),
                "https://dev.example.com/health": Probe(DOWN, 503, 30, "answered 503"),
            }
        )

        self.assertEqual(done, {"probed": 2, "down": 1})
        found = self.health()
        self.assertEqual(found["prod"]["state"], HEALTHY)
        self.assertEqual(found["prod"]["status_code"], 200)
        self.assertEqual(found["prod"]["latency_ms"], 42)
        self.assertIsNotNone(found["prod"]["checked_at"])
        self.assertEqual(found["dev"]["state"], DOWN)
        self.assertEqual(found["dev"]["detail"], "answered 503")

    def test_the_next_round_replaces_the_result(self):
        self.declare("prod", "https://api.example.com/health")
        self.sweep({"https://api.example.com/health": Probe(DOWN, 500, 10)})
        self.sweep({"https://api.example.com/health": Probe(HEALTHY, 200, 10)})

        self.assertEqual(self.health()["prod"]["state"], HEALTHY)

    def test_the_sweep_schedules_the_next_round(self):
        from app.core.db.models import Job

        self.sweep({})

        with self.app.state.db.session() as s:
            queued = s.query(Job).filter_by(kind=Kind.HEALTH_SWEEP, status="queued")

            self.assertEqual(queued.count(), 1)

    def test_a_probe_that_raises_is_down(self):
        from app.services.jobs import JobQueue

        self.declare("prod", "https://api.example.com/health")

        def broken(url: str) -> Probe:
            raise RuntimeError("boom")

        HealthSweep(self.app.state.db, JobQueue(self.app.state.db), broken).run()

        found = self.health()["prod"]
        self.assertEqual(found["state"], DOWN)
        self.assertIn("boom", found["detail"])

    def test_changing_or_clearing_the_url_drops_the_old_result(self):
        self.declare("prod", "https://api.example.com/health")
        self.sweep({"https://api.example.com/health": Probe(HEALTHY, 200, 10)})
        self.declare("prod", "https://api.example.com/ready")

        self.assertEqual(self.health()["prod"]["state"], UNKNOWN)

        self.sweep({"https://api.example.com/ready": Probe(DOWN, 500, 10)})
        self.assertEqual(self.declare("prod", None).status_code, 200)

        found = self.health()["prod"]
        self.assertFalse(found["configured"])
        self.assertEqual(found["state"], UNKNOWN)
        self.assertEqual(self.sweep({}), {"probed": 0, "down": 0})

    def test_only_http_urls_without_credentials_are_accepted(self):
        for bad in (
            "javascript:alert(1)",
            "ftp://example.com/health",
            "api.example.com/health",
            "https://user:pass@api.example.com/health",
        ):
            with self.subTest(url=bad):
                self.assertEqual(self.declare("prod", bad).status_code, 400)

        self.assertFalse(self.health()["prod"]["configured"])

    def test_an_unknown_scope_is_not_found(self):
        self.assertEqual(
            self.declare("nope", "https://api.example.com/health").status_code, 404
        )

    def test_deleting_a_scope_drops_its_result(self):
        self.declare("dev", "https://dev.example.com/health")
        self.sweep({"https://dev.example.com/health": Probe(HEALTHY, 200, 10)})

        self.assertEqual(
            self.client.delete(f"{SCOPES}/dev", headers=self.h()).status_code, 204
        )
        self.assertEqual(set(self.health()), {"prod"})
        self.assertEqual(self.sweep({}), {"probed": 0, "down": 0})

    def test_whoever_reads_the_scopes_reads_the_health_but_managers_declare_it(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                read = self.client.get(f"{SCOPES}/health", headers=self.h())
                write = self.declare("prod", "https://api.example.com/health")

                self.assertEqual(read.status_code, 404 if role == "teamless" else 200)
                self.assertEqual(write.status_code, self.expected(role, MANAGERS), role)

"""Whether Fix with AI can run: the sandbox check a worker taking ai_fix makes, what its heartbeat records, what the AI settings show and the start refusing while no sandbox is ready."""

from __future__ import annotations

import json
import subprocess
import unittest

from app.services.ai_fix.health import (
    SandboxHealth,
    check_sandbox,
    sandbox_status,
)
from app.services.ai_fix.sandbox import SandboxConfig
from tests.test_access import GateCase

READY = json.dumps({"status": "ready", "reason": "", "isolation": "container"})
DOWN = json.dumps(
    {
        "status": "unavailable",
        "reason": "the worker has no docker CLI",
        "isolation": "container",
    }
)


def answering(code: int, calls: list | None = None):
    def run(argv, env=None, **kwargs):
        if calls is not None:
            calls.append((argv, env))

        return subprocess.CompletedProcess(argv, code, b"27.5.1\n", b"Cannot connect")

    return run


class CheckTest(unittest.TestCase):
    def test_process_isolation_is_ready_and_says_what_it_does_not_isolate(self):
        health = check_sandbox(SandboxConfig(kind="process"), which=lambda _: None)

        self.assertTrue(health.ready)
        self.assertIn("no network or filesystem isolation", health.isolation)

    def test_a_container_sandbox_needs_the_docker_cli(self):
        health = check_sandbox(SandboxConfig(), which=lambda _: None)

        self.assertEqual(
            (health.status, health.reason),
            ("unavailable", "the worker has no docker CLI"),
        )

    def test_the_daemon_must_answer_on_the_configured_host(self):
        calls: list = []
        ready = check_sandbox(
            SandboxConfig(docker_host="tcp://sandbox:2375"),
            run=answering(0, calls),
            which=lambda _: "/usr/local/bin/docker",
        )
        down = check_sandbox(
            SandboxConfig(docker_host="tcp://sandbox:2375"),
            run=answering(1),
            which=lambda _: "/usr/local/bin/docker",
        )

        self.assertTrue(ready.ready)
        self.assertEqual(calls[0][0][:2], ["docker", "version"])
        self.assertEqual(calls[0][1]["DOCKER_HOST"], "tcp://sandbox:2375")
        self.assertEqual(
            down.reason, "the Docker daemon at tcp://sandbox:2375 does not answer"
        )

    def test_without_a_host_the_reason_says_what_to_set(self):
        health = check_sandbox(
            SandboxConfig(), run=answering(1), which=lambda _: "docker"
        )

        self.assertIn("set AP_AI_SANDBOX_DOCKER_HOST", health.reason)

    def test_a_check_that_hangs_is_unavailable(self):
        def hangs(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 10)

        self.assertFalse(
            check_sandbox(SandboxConfig(), run=hangs, which=lambda _: "docker").ready
        )


class NetworkTest(unittest.TestCase):
    def test_a_container_says_install_and_relock_reach_the_open_network(self):
        health = check_sandbox(
            SandboxConfig(network="ap-sandbox"),
            run=answering(0),
            which=lambda _: "docker",
        )

        self.assertIn("build, test and lint run with no network", health.network)
        self.assertIn("install and relock reach the open network", health.network)
        self.assertIn("ap-sandbox", health.network)
        self.assertIn("not only the package registries", health.network)

    def test_process_says_nothing_is_network_isolated(self):
        health = check_sandbox(SandboxConfig(kind="process"))

        self.assertTrue(health.network.startswith("not isolated"))

    def test_the_network_reaches_the_settings_with_the_report(self):
        report = json.dumps(
            {"status": "ready", "reason": "", "isolation": "c", "network": "open"}
        )

        self.assertEqual(sandbox_status([("ai_fix", report)]).network, "open")


class StatusTest(unittest.TestCase):
    def test_no_live_worker_taking_ai_fix_is_unavailable(self):
        for reports in ([], [("sync,deploy", READY)]):
            with self.subTest(reports=reports):
                self.assertEqual(
                    sandbox_status(reports).reason, "no live worker takes ai_fix jobs"
                )

    def test_a_ready_worker_wins_over_one_that_is_not(self):
        health = sandbox_status([("ai_fix", DOWN), ("sync,ai_fix", READY)])

        self.assertTrue(health.ready)

    def test_the_reason_of_the_worker_that_cannot_run_it(self):
        self.assertEqual(
            sandbox_status([("ai_fix", DOWN)]),
            SandboxHealth("unavailable", "the worker has no docker CLI", "container"),
        )
        self.assertIn("not checked", sandbox_status([("ai_fix", None)]).reason)


class HeartbeatTest(GateCase):
    def worker(self, report: SandboxHealth):
        from app.services.jobs.worker import Worker

        worker = Worker(self.app.state.db, self.app.state.secrets, "w-test")
        checks: list[int] = []

        def check() -> SandboxHealth:
            checks.append(1)

            return report

        worker.check_sandbox = check

        return worker, checks

    def settings(self) -> dict:
        return self.client.get("/api/v1/settings/ai", headers=self.h()).json()

    def test_a_worker_taking_ai_fix_reports_its_sandbox_once_a_minute(self):
        worker, checks = self.worker(SandboxHealth("ready", "", "container"))

        worker.beat(["ai_fix", "sync"])
        worker.beat(["ai_fix", "sync"])

        self.assertEqual(len(checks), 1)
        self.assertEqual(
            self.settings()["sandbox"],
            {"status": "ready", "reason": "", "isolation": "container", "network": ""},
        )

    def test_a_worker_not_taking_ai_fix_does_not_check(self):
        worker, checks = self.worker(SandboxHealth("ready"))

        worker.beat(["sync"])

        self.assertEqual(checks, [])
        self.assertEqual(
            self.settings()["sandbox"]["reason"], "no live worker takes ai_fix jobs"
        )

    def test_the_settings_show_why_it_cannot_run(self):
        worker, _ = self.worker(
            SandboxHealth("unavailable", "the worker has no docker CLI", "container")
        )

        worker.beat(["ai_fix"])
        sandbox = self.settings()["sandbox"]

        self.assertEqual(
            (sandbox["status"], sandbox["reason"]),
            ("unavailable", "the worker has no docker CLI"),
        )

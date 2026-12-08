"""action_platform.remote.deployments — a deployment by id or the latest, its log and its end."""

from __future__ import annotations

import unittest

from action_platform.core.exception import ActionPlatformError
from action_platform.remote import deployments
from action_platform.remote.schemas import Deployments, JobLogs


class Fake:
    def __init__(self, *states: list[dict]) -> None:
        self.states = list(states)
        self.reads = 0

    def deployments(self, project: str, app: str) -> Deployments:
        rows = self.states[min(self.reads, len(self.states) - 1)]
        self.reads += 1

        return Deployments(targets=[], deployments=rows)

    def job_logs(self, id: str, after: int = 0) -> JobLogs:
        return JobLogs(lines=[], next=after, status="done", finished=True)


def row(id: str, status: str, when: str, job: str | None = "j") -> dict:
    return {
        "id": id,
        "target": "t",
        "kind": "k",
        "version": "1.0.0",
        "status": status,
        "executor": "platform",
        "job_id": job,
        "started_at": when,
    }


class DeploymentsTest(unittest.TestCase):
    def test_the_latest_is_the_one_started_last(self):
        remote = Fake(
            [row("a", "success", "2026-01-02"), row("b", "success", "2026-01-01")]
        )

        self.assertEqual(deployments.find(remote, "p", "a").id, "a")

    def test_an_id_picks_that_deployment(self):
        remote = Fake(
            [row("a", "success", "2026-01-02"), row("b", "success", "2026-01-01")]
        )

        self.assertEqual(deployments.find(remote, "p", "a", "b").id, "b")

    def test_a_missing_id_or_no_rows_is_an_error(self):
        with self.assertRaises(ActionPlatformError):
            deployments.find(Fake([]), "p", "a")

        with self.assertRaises(ActionPlatformError):
            deployments.find(Fake([row("a", "success", "x")]), "p", "a", "zz")

    def test_wait_polls_until_the_deployment_finishes(self):
        remote = Fake(
            [row("a", "queued", "x")],
            [row("a", "running", "x")],
            [row("a", "failure", "x")],
        )
        slept: list[float] = []

        done = deployments.wait(remote, "p", "a", None, 60, sleep=slept.append)

        self.assertEqual(done.status, "failure")
        self.assertEqual(len(slept), 2)

    def test_wait_stops_at_the_deadline(self):
        remote = Fake([row("a", "running", "x")])
        ticks = iter([0.0, 1.0, 100.0])

        done = deployments.wait(
            remote, "p", "a", None, 10, sleep=lambda s: None, clock=lambda: next(ticks)
        )

        self.assertEqual(done.status, "running")
        self.assertFalse(deployments.summary(done).finished)

    def test_logs_need_a_deployment_the_platform_ran(self):
        remote = Fake([row("a", "success", "x", job=None)])
        found = deployments.find(remote, "p", "a")

        with self.assertRaises(ActionPlatformError):
            deployments.logs(remote, found)

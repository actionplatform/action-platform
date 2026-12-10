"""Deployments an observed pipeline still runs: read again on every sweep, and flagged stale past their target's limit."""

from __future__ import annotations

import unittest
import uuid
from datetime import timedelta
from unittest import mock

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TARGETS = {
    "targets": [
        {"name": "lambda", "kind": "aws/lambda"},
        {
            "name": "ghcr",
            "kind": "docker",
            "run_by": "jenkins",
            "job": "team/demo/publish",
            "image": "ghcr.io/acme/demo",
            "stale_after": 10,
        },
        {
            "name": "worker",
            "kind": "docker",
            "run_by": "jenkins",
            "job": "team/demo/worker",
            "image": "ghcr.io/acme/worker",
        },
    ]
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeploymentWatchTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id, {"project": {"name": "demo"}, "deploy": TARGETS}
        )
        self.base = "/api/v1/projects/p1/apps/a1/deployments"

    def deployment(self, target, executor, status, minutes_ago):
        from app.core.db.models import Deployment
        from app.core.shared.clock import now

        moment = now() - timedelta(minutes=minutes_ago)

        with self.app.state.db.session() as s:
            s.add(
                Deployment(
                    id=str(uuid.uuid4()),
                    app_id="a1",
                    target=target,
                    kind="docker",
                    executor=executor,
                    external_ref=str(uuid.uuid4()),
                    version="1.0.0",
                    status=status,
                    started_at=moment,
                    synced_at=moment,
                )
            )

    def queued_syncs(self):
        from sqlalchemy import select

        from app.core.db.models import Job
        from app.services.jobs.kinds import Kind

        with self.app.state.db.session() as s:
            return list(
                s.scalars(select(Job).where(Job.kind == Kind.DEPLOYMENTS_SYNC)).all()
            )

    def sweep(self):
        from app.services.deployments.watch import DeploymentWatch
        from app.services.jobs import JobQueue

        db = self.app.state.db

        return DeploymentWatch(db, JobQueue(db)).sweep()

    def test_a_deployment_running_past_its_target_limit_is_stale(self):
        self.deployment("ghcr", "jenkins", "running", 15)
        self.deployment("worker", "jenkins", "running", 15)
        self.deployment("worker", "jenkins", "queued", 90)
        self.deployment("lambda", "platform", "success", 120)

        rows = self.client.get(self.base, headers=self.h()).json()["deployments"]

        self.assertEqual(
            sorted((r["target"], r["status"], r["stale"]) for r in rows),
            [
                ("ghcr", "running", True),
                ("lambda", "success", False),
                ("worker", "queued", True),
                ("worker", "running", False),
            ],
        )

    def test_the_sweep_queues_one_sync_per_app_with_an_observed_run_in_flight(self):
        self.deployment("ghcr", "jenkins", "running", 5)
        self.deployment("worker", "jenkins", "queued", 5)

        self.assertEqual(self.sweep(), 1)
        self.assertEqual(self.sweep(), 1)

        jobs = self.queued_syncs()

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].app_id, "a1")

    def test_the_sweep_leaves_platform_runs_ended_runs_and_old_ones(self):
        self.deployment("lambda", "platform", "running", 5)
        self.deployment("ghcr", "jenkins", "success", 5)
        self.deployment("worker", "jenkins", "running", 60 * 25)

        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.queued_syncs(), [])

    def test_the_sync_sweep_runs_the_deployment_watch(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        self.deployment("ghcr", "jenkins", "running", 5)
        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        self.assertEqual(handlers.sync_sweep({})["deployment_checks"], 1)

    def test_a_deployments_sync_job_reads_the_observed_pipelines(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        with (
            mock.patch.object(
                handlers, "_url_of", return_value="https://github.com/acme/demo.git"
            ),
            mock.patch(
                "app.services.jobs.handlers.sync_observed",
                return_value={"ghcr": None, "worker": "down"},
            ) as synced,
        ):
            done = handlers.deployments_sync(
                {
                    "registry_id": self.registry_id,
                    "organization_id": self.org["id"],
                    "app_id": "a1",
                }
            )

        self.assertEqual(synced.call_args.args[2], self.org["id"])
        self.assertEqual(done, {"deployments": "worker: down"})

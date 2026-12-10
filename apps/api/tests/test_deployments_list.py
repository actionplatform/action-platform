"""The deployments list: a short history filtered by scope and target, apart from the newest deployment of each target and scope."""

from __future__ import annotations

import unittest
import uuid
from datetime import timedelta

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TARGETS = {
    "targets": [
        {"name": "lambda", "kind": "aws/lambda", "stages": ["dev", "prod"]},
        {
            "name": "worker",
            "kind": "docker",
            "run_by": "jenkins",
            "job": "team/demo/worker",
            "image": "ghcr.io/acme/worker",
            "stages": ["prod"],
        },
    ]
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeploymentsListTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id, {"project": {"name": "demo"}, "deploy": TARGETS}
        )
        self.base = "/api/v1/projects/p1/apps/a1/deployments"
        self.deployment("lambda", "dev", "1.0.0", "success", 50)
        self.deployment("lambda", "prod", "1.0.0", "success", 40)
        self.deployment("lambda", "prod", "1.1.0", "failure", 30)
        self.deployment("worker", "prod", "1.0.0", "success", 20)
        self.deployment("worker", "prod", "1.1.0", "running", 10)

    def deployment(self, target, stage, version, status, minutes_ago):
        from app.core.db.models import Deployment
        from app.core.shared.clock import now

        moment = now() - timedelta(minutes=minutes_ago)

        with self.app.state.db.session() as s:
            s.add(
                Deployment(
                    id=f"{target}-{stage}-{version}",
                    app_id="a1",
                    target=target,
                    kind="docker",
                    stage=stage,
                    executor="platform" if target == "lambda" else "jenkins",
                    external_ref=str(uuid.uuid4()),
                    version=version,
                    status=status,
                    started_at=moment,
                    synced_at=moment,
                )
            )

    def get(self, **params):
        res = self.client.get(self.base, params=params, headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def test_without_parameters_every_deployment_is_listed_as_before(self):
        body = self.get()

        self.assertEqual(len(body["deployments"]), 5)
        self.assertEqual(len(body["targets"]), 2)

    def test_limit_keeps_the_newest(self):
        body = self.get(limit=2)

        self.assertEqual(
            [d["id"] for d in body["deployments"]],
            ["worker-prod-1.1.0", "worker-prod-1.0.0"],
        )

    def test_stage_and_target_filter_the_history_and_the_summary(self):
        body = self.get(stage="prod", target="lambda")

        self.assertEqual(
            [d["id"] for d in body["deployments"]],
            ["lambda-prod-1.1.0", "lambda-prod-1.0.0"],
        )
        self.assertEqual(
            [(s["target"], s["stage"]) for s in body["summary"]], [("lambda", "prod")]
        )

    def test_the_summary_has_the_newest_of_each_scope_and_what_is_live(self):
        summary = {(s["target"], s["stage"]): s for s in self.get(limit=1)["summary"]}

        self.assertEqual(
            sorted(summary), [("lambda", "dev"), ("lambda", "prod"), ("worker", "prod")]
        )
        self.assertEqual(
            (
                summary[("lambda", "prod")]["version"],
                summary[("lambda", "prod")]["status"],
            ),
            ("1.1.0", "failure"),
        )
        self.assertEqual(summary[("lambda", "prod")]["live_version"], "1.0.0")
        self.assertEqual(summary[("worker", "prod")]["status"], "running")
        self.assertEqual(summary[("worker", "prod")]["live_version"], "1.0.0")
        self.assertEqual(summary[("lambda", "dev")]["live_version"], "1.0.0")

    def test_sync_takes_the_same_filters(self):
        res = self.client.post(
            f"{self.base}/sync", params={"limit": 1, "stage": "dev"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            [d["id"] for d in res.json()["deployments"]], ["lambda-dev-1.0.0"]
        )

    def test_a_limit_outside_one_to_two_hundred_is_refused(self):
        for wrong in (0, 201):
            res = self.client.get(self.base, params={"limit": wrong}, headers=self.h())

            self.assertEqual(res.status_code, 422, res.text)

"""Deployments run step by step: the plan stored when the deploy starts, one job per step, waits rescheduled instead of slept, and the controls between steps."""

from __future__ import annotations

import unittest
from datetime import timedelta

from action_platform.core.rollout import OperationResult
from action_platform.testing.operations import MockOperations, MockTarget
from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1"


class Flaky(MockOperations):
    """deploy_new is called, then the worker dies before the answer is stored."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.crashes = 1

    def deploy_new(self, ctx):
        found = super().deploy_new(ctx)

        if self.crashes:
            self.crashes -= 1
            raise RuntimeError("worker lost")

        return found


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RolloutCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev")
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "mock", "kind": "mock"}]},
            },
        )
        self.ops: MockOperations | None = MockOperations()
        self.target = MockTarget()
        self.patch(
            "action_platform.core.module.load_deploy_targets",
            value=lambda: {"mock": self.build},
        )

    def build(self, **options):
        self.target.ops = self.ops

        return self.target

    def deploy(self, **body):
        return self.client.post(
            f"{BASE}/deploy",
            json={"stage": "dev", "version": "1.2.3", "dry_run": False, **body},
            headers=self.h(),
        )

    def work(self) -> None:
        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

    def due(self) -> None:
        """Every wait over and every queued job due — time passes without anyone sleeping."""
        from app.core.db.models import DeploymentStep, Job
        from app.core.shared.clock import now

        past = now() - timedelta(seconds=1)

        with self.app.state.db.session() as s:
            for step in s.query(DeploymentStep).filter(
                DeploymentStep.not_before.is_not(None)
            ):
                step.not_before = past

            for job in s.query(Job).filter(Job.status == "queued"):
                job.run_after = past

    def settle(self) -> None:
        for _ in range(20):
            self.due()
            self.work()

    def deployment(self) -> dict:
        rows = self.client.get(f"{BASE}/deployments", headers=self.h()).json()
        self.assertEqual(len(rows["deployments"]), 1, rows)

        return rows["deployments"][0]

    def steps(self, id: str) -> list[tuple[str, str]]:
        res = self.client.get(f"{BASE}/deployments/{id}/steps", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return [(s["kind"], s["status"]) for s in res.json()]

    def rows(self) -> list[dict]:
        return self.client.get(f"{BASE}/deployments", headers=self.h()).json()[
            "deployments"
        ]

    def details(self, id: str) -> list[str]:
        res = self.client.get(f"{BASE}/deployments/{id}/steps", headers=self.h())

        return [
            (s["result"] or {}).get("detail")
            for s in res.json()
            if s["status"] == "skipped"
        ]

    def control(self, id: str, action: str):
        return self.client.post(f"{BASE}/deployments/{id}/{action}", headers=self.h())

    def queued_steps(self) -> list:
        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [
                j.run_after
                for j in s.query(Job).filter(
                    Job.kind == Kind.DEPLOY_STEP, Job.status == "queued"
                )
            ]


class CatalogTest(RolloutCase):
    def test_every_strategy_with_its_schema_and_the_safety_schema(self):
        res = self.client.get("/api/v1/deploy-strategies", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(
            [s["id"] for s in body["strategies"]],
            ["recreate", "rolling", "blue_green", "canary", "shadow"],
        )
        canary = body["strategies"][3]
        self.assertEqual(
            canary["needs"], ["deploy_new", "shift", "health", "retire_old"]
        )
        self.assertEqual(
            canary["config_schema"]["properties"]["steps"]["default"][0],
            {"weight": 5, "pause_seconds": 300},
        )
        self.assertEqual(
            body["safety_schema"]["properties"]["auto_rollback"]["default"], True
        )
        blue_green = body["strategies"][2]["config_schema"]["properties"]
        self.assertEqual(
            {k: blue_green[k]["default"] for k in blue_green},
            {
                "bake_seconds": 300,
                "keep_old_seconds": 0,
                "block_size": 10,
                "swap_interval_seconds": 60,
                "monitored": True,
                "max_failures": 0,
            },
        )

    def test_a_scope_lists_what_its_targets_support(self):
        self.ops = MockOperations({"deploy_new", "shift", "retire_old", "health"})

        res = self.client.get(f"{BASE}/scopes/dev/strategies", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        found = {s["id"]: s for s in res.json()}
        self.assertTrue(found["recreate"]["supported"])
        self.assertTrue(found["canary"]["supported"])
        self.assertFalse(found["shadow"]["supported"])
        self.assertIn("mirror", found["shadow"]["reason"])
        self.assertEqual(found["rolling"]["missing"], ["replace"])
        self.assertEqual(
            self.client.get(
                f"{BASE}/scopes/nope/strategies", headers=self.h()
            ).status_code,
            404,
        )


class RecreateTest(RolloutCase):
    def test_the_default_deploy_is_todays_deploy(self):
        self.ops = None

        res = self.deploy()
        self.assertEqual(res.status_code, 202, res.text)
        self.work()

        row = self.deployment()
        self.assertEqual((row["status"], row["strategy"]), ("success", "recreate"))
        self.assertEqual(self.target.deployed, ["1.2.3"])
        self.assertEqual(self.steps(row["id"]), [])
        self.assertEqual(self.queued_steps(), [])

    def test_recreate_with_approval_waits_then_deploys_through_the_target(self):
        self.ops = None

        self.deploy(safety={"manual_approval": True})
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "awaiting_approval")
        self.assertEqual(self.target.deployed, [])

        self.assertEqual(self.control(row["id"], "promote").status_code, 202)
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.target.deployed, ["1.2.3"])
        self.assertEqual(
            self.steps(row["id"]),
            [
                ("approval", "succeeded"),
                ("deploy_new", "succeeded"),
                ("retire_old", "skipped"),
            ],
        )

    def test_the_steps_of_several_deployments_come_in_one_read(self):
        self.ops = None

        self.deploy(safety={"manual_approval": True})
        self.work()
        row = self.deployment()

        res = self.client.get(
            f"{BASE}/deployments/steps",
            params=[("deployment_id", row["id"]), ("deployment_id", "missing")],
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(
            [(s["kind"], s["status"]) for s in body[row["id"]]],
            self.steps(row["id"]),
        )
        self.assertNotIn("missing", body)

    def test_a_step_that_ran_keeps_the_job_that_ran_it(self):
        from app.core.db.models import Job

        self.ops = None

        self.deploy(safety={"manual_approval": True})
        self.work()
        row = self.deployment()
        self.control(row["id"], "promote")
        self.work()

        res = self.client.get(f"{BASE}/deployments/{row['id']}/steps", headers=self.h())
        by_kind = {s["kind"]: s["job_id"] for s in res.json()}

        self.assertIsNone(by_kind["approval"])
        self.assertIsNotNone(by_kind["deploy_new"])

        with self.app.state.db.session() as s:
            job = s.get(Job, by_kind["deploy_new"])
            self.assertEqual(job.kind, "deploy_step")


class ValidationTest(RolloutCase):
    def test_an_unknown_strategy_or_a_bad_config_is_refused_before_a_job(self):
        for body in (
            {"strategy": "teleport"},
            {"strategy": "rolling", "strategy_config": {"batch_percent": 0}},
            {"strategy": "canary", "safety": {"manual_approval": "yes"}},
        ):
            with self.subTest(body=body):
                res = self.deploy(**body)

                self.assertEqual(res.status_code, 400, res.text)

    def test_a_strategy_the_target_cannot_run_fails_naming_the_missing_operations(self):
        from app.core.db.models import Job

        self.ops = None

        self.assertEqual(self.deploy(strategy="canary").status_code, 202)
        self.work()

        with self.app.state.db.session() as s:
            job = s.query(Job).filter(Job.kind == Kind.DEPLOY).one()
            self.assertEqual(job.status, "failed")
            self.assertIn("deploy_new", job.error)

        self.assertEqual(self.deployment()["status"], "failure")
        self.assertEqual(self.target.deployed, [])


class CanaryTest(RolloutCase):
    CONFIG = {
        "steps": [
            {"weight": 50, "pause_seconds": 60},
            {"weight": 100, "pause_seconds": 0},
        ]
    }

    def test_steps_run_in_order_and_a_pause_is_rescheduled_not_slept(self):
        from app.core.shared.clock import now

        self.assertEqual(
            self.deploy(strategy="canary", strategy_config=self.CONFIG).status_code, 202
        )
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "running")
        self.assertEqual(row["operations"], sorted(self.ops.supports()))
        self.assertEqual(
            self.steps(row["id"]),
            [
                ("deploy_new", "succeeded"),
                ("shift", "succeeded"),
                ("pause", "waiting"),
                ("health", "pending"),
                ("shift", "pending"),
                ("health", "pending"),
                ("retire_old", "pending"),
            ],
        )
        self.assertEqual(self.ops.called(), ["deploy_new", "shift"])
        due = self.queued_steps()
        self.assertEqual(len(due), 1)
        self.assertGreater(due[0], now() + timedelta(seconds=50))

        self.due()
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(
            self.ops.called(),
            ["deploy_new", "shift", "health", "shift", "health", "retire_old"],
        )
        self.assertEqual(
            [p.get("weight") for op, p in self.ops.calls if op == "shift"], [50, 100]
        )

    def test_a_deploy_to_the_scope_waits_while_one_is_paused(self):
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        self.assertEqual(self.control(row["id"], "pause").status_code, 200)
        again = self.deploy()

        self.assertEqual(again.status_code, 409, again.text)
        self.assertIn("paused", again.text)

    def test_pause_holds_the_plan_and_resume_continues(self):
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        paused = self.control(row["id"], "pause")
        self.assertEqual(paused.status_code, 200, paused.text)
        self.assertEqual(paused.json()["deployment"]["status"], "paused")
        self.due()
        self.work()

        self.assertEqual(self.ops.called(), ["deploy_new", "shift"])
        self.assertEqual(self.control(row["id"], "pause").status_code, 409)

        self.assertEqual(self.control(row["id"], "resume").status_code, 202)
        self.due()
        self.work()

        self.assertEqual(self.deployment()["status"], "success")

    def test_promote_skips_the_current_wait(self):
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        res = self.control(row["id"], "promote")
        self.assertEqual(res.status_code, 202, res.text)
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.steps(row["id"])[2], ("pause", "skipped"))


class ApprovalTest(RolloutCase):
    def test_manual_approval_waits_and_promote_continues(self):
        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
            safety={"manual_approval": True},
        )
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "awaiting_approval")
        self.assertEqual(self.ops.called(), ["deploy_new", "health"])
        self.assertEqual(self.queued_steps(), [])
        self.assertEqual(self.deploy().status_code, 409)

        res = self.control(row["id"], "promote")
        self.assertEqual(res.status_code, 202, res.text)
        self.assertTrue(res.json()["queued"])
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(
            self.ops.called(), ["deploy_new", "health", "shift", "retire_old"]
        )
        events = self.client.get(
            f"{BASE}/deployments/{row['id']}/events", headers=self.h()
        ).json()
        self.assertIn(("approved", "Ana"), [(e["kind"], e["actor"]) for e in events])

    def test_promote_with_nothing_waiting_is_refused(self):
        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
        )
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "success")
        self.assertEqual(self.control(row["id"], "promote").status_code, 409)
        self.assertEqual(self.control("nope", "promote").status_code, 404)


class RollbackTest(RolloutCase):
    CONFIG = {"steps": [{"weight": 100, "pause_seconds": 0}]}

    def test_a_failed_health_check_rolls_back(self):
        self.ops.answer("health", OperationResult(False, "5xx above threshold"))

        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "rolled_back")
        self.assertIn("5xx", row["error"])
        self.assertEqual(
            self.ops.called(), ["deploy_new", "shift", "health", "rollback"]
        )
        self.assertEqual(
            self.steps(row["id"]),
            [
                ("deploy_new", "succeeded"),
                ("shift", "succeeded"),
                ("health", "failed"),
                ("retire_old", "cancelled"),
                ("rollback", "succeeded"),
            ],
        )

    def test_each_step_job_logs_its_step_and_outcome(self):
        from app.core.db.models import Job
        from app.services.jobs.logs import JobLogs

        self.ops.answer("health", OperationResult(False, "5xx above threshold"))
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()

        with self.app.state.db.session() as s:
            ids = [
                j.id
                for j in s.query(Job)
                .filter(Job.kind == Kind.DEPLOY_STEP)
                .order_by(Job.created_at)
            ]

        logs = JobLogs(self.app.state.db)
        text = "\n".join(row.line for id in ids for row in logs.after(id))

        self.assertIn("step 1 of 4: deploy_new (weight 0) · 1.2.3 to dev on mock", text)
        self.assertIn("step 2 of 4: shift (weight 100)", text)
        self.assertIn("health failed: 5xx above threshold", text)
        self.assertIn("rolls back (health): health failed: 5xx above threshold", text)
        self.assertIn(": rolled_back", text)

    def test_without_auto_rollback_a_failed_health_check_fails(self):
        self.ops.answer("health", OperationResult(False, "5xx"))

        self.deploy(
            strategy="canary",
            strategy_config=self.CONFIG,
            safety={"auto_rollback": False},
        )
        self.work()

        self.assertEqual(self.deployment()["status"], "failure")
        self.assertNotIn("rollback", self.ops.called())


class MaxFailuresTest(RolloutCase):
    CONFIG = {
        "bake_seconds": 0,
        "block_size": 50,
        "swap_interval_seconds": 0,
        "max_failures": 1,
    }

    def test_a_failed_health_check_within_the_budget_is_recorded_and_the_plan_goes_on(
        self,
    ):
        self.ops.answer(
            "health",
            OperationResult(True, "ok"),
            OperationResult(False, "5xx above threshold"),
            OperationResult(True, "ok"),
        )

        self.deploy(strategy="blue_green", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "success")
        self.assertEqual(
            self.ops.called(),
            ["deploy_new", "health", "shift", "health", "shift", "retire_old"],
        )
        self.assertEqual(self.steps(row["id"])[3], ("health", "failed"))
        events = self.client.get(
            f"{BASE}/deployments/{row['id']}/events", headers=self.h()
        ).json()
        tolerated = [e for e in events if e["kind"] == "health_tolerated"]
        self.assertEqual(len(tolerated), 1)
        self.assertIn("1 of 1", tolerated[0]["title"])
        self.assertIn("5xx", tolerated[0]["detail"])

    def test_one_failure_past_the_budget_rolls_back(self):
        self.ops.answer("health", OperationResult(False, "5xx above threshold"))

        self.deploy(strategy="blue_green", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "rolled_back")
        self.assertEqual(
            self.ops.called(),
            ["deploy_new", "health", "shift", "health", "rollback"],
        )

    def test_without_a_budget_the_first_failure_rolls_back(self):
        self.ops.answer("health", OperationResult(False, "5xx"))

        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
        )
        self.work()

        self.assertEqual(self.deployment()["status"], "rolled_back")
        self.assertEqual(self.ops.called(), ["deploy_new", "health", "rollback"])


class AbortTest(RolloutCase):
    def awaiting(self) -> str:
        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
            safety={"manual_approval": True},
        )
        self.work()
        row = self.deployment()
        self.assertEqual(row["status"], "awaiting_approval")

        return row["id"]

    def test_abort_rolls_back_when_the_target_can(self):
        id = self.awaiting()

        res = self.control(id, "abort")
        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(res.json()["deployment"]["status"], "rolling_back")
        self.work()

        self.assertEqual(self.deployment()["status"], "aborted")
        self.assertEqual(self.ops.called(), ["deploy_new", "health", "rollback"])
        self.assertEqual(self.control(id, "abort").status_code, 409)

    def test_abort_without_rollback_stops_and_says_what_is_live(self):
        self.ops = MockOperations({"deploy_new", "health", "shift", "retire_old"})
        id = self.awaiting()

        res = self.control(id, "abort")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["deployment"]["status"], "aborted")
        self.assertIn("serves no traffic", res.json()["live"])
        self.assertEqual(self.queued_steps(), [])


class RestartTest(RolloutCase):
    def test_a_step_whose_worker_died_is_asked_for_its_status_not_called_again(self):
        self.ops = Flaky()
        self.ops.answer("status", OperationResult(True, data={"state": "succeeded"}))

        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
        )
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "running")
        self.assertEqual(self.steps(row["id"])[0], ("deploy_new", "running"))

        self.due()
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.ops.called("deploy_new"), ["deploy_new"])
        self.assertEqual(
            self.ops.called(),
            ["deploy_new", "status", "health", "shift", "retire_old"],
        )

    def test_a_status_that_knows_nothing_calls_the_operation_again(self):
        self.ops = Flaky()
        self.ops.answer("status", OperationResult(False, "unknown"))

        self.deploy(
            strategy="blue_green",
            strategy_config={"bake_seconds": 0, "block_size": 100},
        )
        self.work()
        self.due()
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.ops.called("deploy_new"), ["deploy_new", "deploy_new"])


class NativeTest(RolloutCase):
    def test_a_native_strategy_is_started_once_and_followed_with_status(self):
        self.ops = MockOperations({"status", "rollback"}, native={"canary"})
        self.ops.answer(
            "status",
            OperationResult(True, data={"state": "running"}),
            OperationResult(True, "done", data={"state": "succeeded"}),
        )

        self.deploy(strategy="canary")
        self.work()
        row = self.deployment()

        self.assertEqual(self.steps(row["id"]), [("native", "running")])
        self.assertEqual(self.ops.called(), ["native"])

        self.due()
        self.work()
        self.assertEqual(self.deployment()["status"], "running")
        self.due()
        self.work()

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.ops.called(), ["native", "status", "status"])
        self.assertEqual(self.ops.calls[0][1]["strategy"], "canary")


class TrafficTest(RolloutCase):
    CONFIG = {
        "steps": [
            {"weight": 10, "pause_seconds": 60},
            {"weight": 100, "pause_seconds": 0},
        ]
    }

    def test_each_step_says_the_share_it_aims_at(self):
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        row = self.deployment()
        res = self.client.get(
            f"{BASE}/deployments/{row['id']}/steps", headers=self.h()
        ).json()

        self.assertEqual(
            [(s["kind"], s["target_percent"]) for s in res],
            [
                ("deploy_new", 0),
                ("shift", 10),
                ("pause", None),
                ("health", None),
                ("shift", 100),
                ("health", None),
                ("retire_old", 100),
            ],
        )

    def test_the_split_follows_the_last_traffic_step_while_a_pause_waits(self):
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        traffic = self.deployment()["traffic"]

        self.assertEqual(
            (traffic["current_percent"], traffic["new_percent"], traffic["observed"]),
            (90, 10, False),
        )
        self.assertEqual(traffic["new_release"], "1.2.3")
        self.assertEqual(traffic["step"], 1)

    def test_what_the_provider_reports_wins(self):
        self.ops.answer(
            "shift",
            OperationResult(
                True,
                "2 serves 10%, 1 90%",
                "2",
                {
                    "traffic": {
                        "current_version": "1",
                        "new_version": "2",
                        "current_percent": 88,
                        "new_percent": 12,
                    }
                },
            ),
        )
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        traffic = self.deployment()["traffic"]

        self.assertEqual(
            {
                k: traffic[k]
                for k in (
                    "current_version",
                    "new_version",
                    "current_percent",
                    "new_percent",
                    "observed",
                )
            },
            {
                "current_version": "1",
                "new_version": "2",
                "current_percent": 88,
                "new_percent": 12,
                "observed": True,
            },
        )

    def test_a_rollback_puts_the_split_back_on_the_current_version(self):
        self.ops.answer("health", OperationResult(False, "5xx"))
        self.deploy(
            strategy="canary",
            strategy_config={"steps": [{"weight": 100, "pause_seconds": 0}]},
        )
        self.work()
        row = self.deployment()

        self.assertEqual(row["status"], "rolled_back")
        self.assertEqual(
            (row["traffic"]["current_percent"], row["traffic"]["new_percent"]),
            (100, 0),
        )

    def test_a_deploy_in_one_go_has_no_split(self):
        self.ops = None
        self.deploy()
        self.work()

        self.assertIsNone(self.deployment()["traffic"])


def alone(
    current_version: str | None = None, new_percent: int = 100
) -> OperationResult:
    return OperationResult(
        True,
        "deployed",
        "2",
        {
            "new_version": "2",
            "traffic": {
                "current_version": current_version,
                "new_version": "2",
                "current_percent": 100 - new_percent if current_version else 0,
                "new_percent": new_percent,
            },
        },
    )


class FirstDeployTest(RolloutCase):
    CONFIG = {
        "steps": [
            {"weight": 5, "pause_seconds": 300},
            {"weight": 25, "pause_seconds": 300},
            {"weight": 100, "pause_seconds": 0},
        ]
    }
    LEFT = [
        ("deploy_new", "succeeded"),
        ("shift", "skipped"),
        ("pause", "succeeded"),
        ("health", "succeeded"),
        ("shift", "skipped"),
        ("pause", "succeeded"),
        ("health", "succeeded"),
        ("shift", "skipped"),
        ("health", "succeeded"),
        ("retire_old", "skipped"),
    ]

    def test_a_canary_to_a_scope_with_nothing_live_deploys_waits_checks_health_and_ends(
        self,
    ):
        from action_platform.core.rollout import FIRST_DEPLOY

        self.ops.answer("deploy_new", alone())
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        self.assertEqual(self.deployment()["status"], "running")
        self.settle()
        row = self.deployment()

        self.assertEqual(row["status"], "success")
        self.assertEqual(self.steps(row["id"]), self.LEFT)
        self.assertEqual(
            self.ops.called(), ["deploy_new", "health", "health", "health"]
        )
        self.assertEqual(set(self.details(row["id"])), {FIRST_DEPLOY})
        self.assertEqual(self.queued_steps(), [])
        self.assertEqual(
            {
                k: row["traffic"][k]
                for k in (
                    "current_version",
                    "current_release",
                    "current_percent",
                    "new_percent",
                    "observed",
                    "first_deploy",
                )
            },
            {
                "current_version": None,
                "current_release": None,
                "current_percent": 0,
                "new_percent": 100,
                "observed": True,
                "first_deploy": True,
            },
        )

    def test_a_provider_that_flags_a_first_deploy_without_a_split(self):
        self.ops.answer(
            "deploy_new", OperationResult(True, "first", "2", {"first_deploy": True})
        )
        self.deploy(strategy="blue_green")
        self.work()
        self.settle()
        row = self.deployment()

        self.assertEqual(row["status"], "success")
        self.assertEqual(self.ops.called()[:2], ["deploy_new", "health"])
        self.assertEqual(
            (
                row["traffic"]["current_percent"],
                row["traffic"]["new_percent"],
                row["traffic"]["observed"],
                row["traffic"]["first_deploy"],
            ),
            (0, 100, False, True),
        )

    def test_the_first_shift_that_finds_nothing_beside_the_new_version_skips_the_rest(
        self,
    ):
        self.ops.answer("shift", alone())
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        self.settle()
        row = self.deployment()

        self.assertEqual(row["status"], "success")
        self.assertEqual(
            self.steps(row["id"]),
            [
                ("deploy_new", "succeeded"),
                ("shift", "succeeded"),
                *self.LEFT[2:],
            ],
        )
        self.assertEqual(
            self.ops.called(), ["deploy_new", "shift", "health", "health", "health"]
        )

    def test_a_second_deploy_runs_every_shift(self):
        self.deploy()
        self.work()
        self.ops.answer("deploy_new", alone("1", 0))
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        rows = self.rows()
        row = next(r for r in rows if r["strategy"] == "canary")

        self.assertEqual(row["status"], "running")
        self.assertEqual(
            self.steps(row["id"])[:4],
            [
                ("deploy_new", "succeeded"),
                ("shift", "succeeded"),
                ("pause", "waiting"),
                ("health", "pending"),
            ],
        )
        self.assertFalse(row["traffic"]["first_deploy"])
        self.assertEqual(row["traffic"]["current_release"], "1.2.3")

    def test_a_redeploy_whose_version_is_already_live_says_so(self):
        from action_platform.core.rollout import ALREADY_LIVE

        self.deploy()
        self.work()
        self.ops.answer("deploy_new", alone())
        self.deploy(strategy="canary", strategy_config=self.CONFIG)
        self.work()
        self.settle()
        row = next(r for r in self.rows() if r["strategy"] == "canary")

        self.assertEqual(row["status"], "success")
        self.assertEqual(set(self.details(row["id"])), {ALREADY_LIVE})
        self.assertFalse(row["traffic"]["first_deploy"])


class FirstDeployApprovalTest(RolloutCase):
    CONFIG = FirstDeployTest.CONFIG

    def canary(self, **safety) -> dict:
        self.deploy(
            strategy="canary",
            strategy_config=self.CONFIG,
            safety={"manual_approval": True, **safety},
        )
        self.work()

        return next(r for r in self.rows() if r["strategy"] == "canary")

    def approval(self, id: str) -> dict:
        res = self.client.get(f"{BASE}/deployments/{id}/steps", headers=self.h())

        return next(s for s in res.json() if s["kind"] == "approval")

    def test_off_a_first_deploy_still_waits_for_approval(self):
        self.ops.answer("deploy_new", alone())
        row = self.canary()

        self.assertEqual(row["status"], "awaiting_approval")
        self.assertEqual(self.approval(row["id"])["status"], "waiting")
        self.assertEqual(self.ops.called(), ["deploy_new"])

    def test_on_a_first_deploy_skips_the_approval_with_the_reason(self):
        from action_platform.core.rollout import APPROVAL_SKIPPED, FIRST_DEPLOY

        self.ops.answer("deploy_new", alone())
        self.canary(skip_approval_on_first_deploy=True)
        self.settle()
        row = next(r for r in self.rows() if r["strategy"] == "canary")

        approval = self.approval(row["id"])
        self.assertEqual(row["status"], "success")
        self.assertEqual(approval["status"], "skipped")
        self.assertEqual(approval["result"]["detail"], APPROVAL_SKIPPED)
        self.assertEqual(set(self.details(row["id"])), {FIRST_DEPLOY, APPROVAL_SKIPPED})
        self.assertEqual(
            self.ops.called(), ["deploy_new", "health", "health", "health"]
        )

    def test_on_a_second_deploy_still_waits_for_approval(self):
        self.deploy()
        self.work()
        self.ops.answer("deploy_new", alone("1", 0))
        row = self.canary(skip_approval_on_first_deploy=True)

        self.assertEqual(row["status"], "awaiting_approval")
        self.assertEqual(self.approval(row["id"])["status"], "waiting")

    def test_on_a_redeploy_already_live_still_waits_for_approval(self):
        self.deploy()
        self.work()
        self.ops.answer("deploy_new", alone())
        row = self.canary(skip_approval_on_first_deploy=True)

        self.assertEqual(row["status"], "awaiting_approval")
        self.assertEqual(self.approval(row["id"])["status"], "waiting")

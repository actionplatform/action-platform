"""An approved request that runs records `approval.executed` with its outcome and job: on the request's events, its timeline, the plugins' feed and the organization's audit trail."""

from __future__ import annotations

import subprocess
import unittest

from tests.roles import ROLES
from tests.test_approval_gate import ApprovalCase
from tests.test_audit_events import recorded

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

EXECUTED = "approval.executed"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ExecutedCase(ApprovalCase):
    def kinds(self, id: str) -> list[str]:
        from sqlalchemy import select

        from app.modules.governance.models import ApprovalEvent

        with self.app.state.db.session() as s:
            return [
                e.kind
                for e in s.scalars(
                    select(ApprovalEvent)
                    .where(ApprovalEvent.request_id == id)
                    .order_by(ApprovalEvent.at)
                )
            ]

    def executed(self, id: str, token: str | None = None) -> dict:
        found = [
            e
            for e in self.request(id, token or self.bea)["events"]
            if e["kind"] == EXECUTED
        ]
        self.assertEqual(len(found), 1, found)

        return found[0]

    def approved_deploy(self) -> str:
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.decide(id, self.bea)
        self.work()

        return id


class DeployExecutedTest(ExecutedCase):
    def test_a_deploy_that_ships_records_executed_ok_with_its_job(self):
        id = self.approved_deploy()
        found = self.request(id, self.bea)
        event = self.executed(id)

        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(event["outcome"], "ok")
        self.assertEqual(event["job"], found["job_id"])
        self.assertEqual(self.kinds(id).count(EXECUTED), 1)
        self.assertEqual(found["snapshot"]["executed"]["ok"], True)

    def test_a_deploy_that_fails_records_executed_failed(self):
        from action_platform.core.context import DeployResult

        self.target.deploy = lambda ctx: DeployResult(
            ok=False, target="mock", version=ctx.next_version, error="boom"
        )
        id = self.approved_deploy()

        self.assertEqual(self.deployment()["status"], "failure")
        self.assertEqual(self.executed(id)["outcome"], "failed")

    def test_a_deploy_ended_outside_a_step_is_reported_by_the_sweep(self):
        from app.core.db.models import Deployment
        from app.modules.governance.services.approvals import (
            ApprovalRequests,
            ApprovalSweep,
        )
        from app.services.jobs import JobQueue

        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()
        self.decide(id, self.bea)

        with self.app.state.db.session() as s:
            for row in s.query(Deployment):
                row.status = "aborted"

        self.assertNotIn(EXECUTED, self.kinds(id))
        queue = JobQueue(self.app.state.db)
        ApprovalSweep(
            self.app.state.db, queue, ApprovalRequests(self.app.state.db, queue)
        ).run()

        self.assertEqual(self.executed(id)["outcome"], "failed")
        self.assertIn("aborted", self.executed(id)["detail"])

    def test_a_long_failure_is_cut_short(self):
        from app.modules.governance.services.approvals import ApprovalRequests
        from app.services.jobs import JobQueue

        id = self.approved_deploy()

        with self.app.state.db.session() as s:
            from app.modules.governance.models import ApprovalRequest

            row = s.get(ApprovalRequest, id)
            row.snapshot = "{}"

        ApprovalRequests(self.app.state.db, JobQueue(self.app.state.db)).executed(
            id, False, "j1", "x" * 5000
        )
        details = [
            e["detail"] or ""
            for e in self.request(id, self.bea)["events"]
            if e["kind"] == EXECUTED
        ]

        self.assertTrue(all(len(d) <= 500 for d in details), details)

    def test_a_rejected_or_waiting_request_records_nothing(self):
        self.policy("deploy_high_medium")
        waiting = self.requested()
        self.work()

        self.assertNotIn(EXECUTED, self.kinds(waiting))

        self.decide(waiting, self.bea, "reject")
        self.work()
        self.assertNotIn(EXECUTED, self.kinds(waiting))

    def test_the_timeline_lists_every_event_in_order(self):
        id = self.approved_deploy()
        kinds = [e["kind"] for e in self.request(id, self.bea)["events"]]

        self.assertEqual(kinds[0], "approval.requested")
        self.assertLess(kinds.index("approval.decided"), kinds.index(EXECUTED))

    def test_the_list_carries_no_timeline(self):
        self.approved_deploy()
        items = self.client.get("/api/v1/approvals", headers=self.h(self.bea)).json()[
            "items"
        ]

        self.assertTrue(items)
        self.assertTrue(all(i["events"] is None for i in items))

    def test_the_plugins_feed_gets_the_outcome(self):
        import json

        from sqlalchemy import select

        from app.modules.governance.models import ApprovalEvent

        id = self.approved_deploy()

        with self.app.state.db.session() as s:
            event = s.scalars(
                select(ApprovalEvent).where(
                    ApprovalEvent.request_id == id, ApprovalEvent.kind == EXECUTED
                )
            ).one()
            payload = json.loads(event.payload)

        self.assertEqual(payload["kind"], EXECUTED)
        self.assertEqual(payload["execution"]["outcome"], "ok")
        self.assertTrue(payload["execution"]["job"])


class ReleaseExecutedTest(ExecutedCase):
    def setUp(self):
        super().setUp()
        subprocess.run(
            ["git", "-C", str(self.repo), "branch", "feature/9", "main"], check=True
        )

    def test_an_approved_release_records_executed_with_its_job(self):
        self.policy("release")
        res = self.client.post(
            f"/api/v1/apps/{self.registry_id}/release",
            json={"level": "patch", "dry_run": False, "branch": "feature/9"},
            headers=self.h(),
        )
        id = res.json()["approval"]
        self.work()
        self.decide(id, self.bea)
        self.work()
        found = self.request(id, self.bea)
        event = self.executed(id)

        self.assertTrue(found["snapshot"]["outcome"]["ok"])
        self.assertEqual(event["outcome"], "ok")
        self.assertEqual(event["job"], found["snapshot"]["outcome"]["job"])


class WhoSeesItTest(ExecutedCase):
    def test_whoever_sees_the_request_sees_its_execution(self):
        id = self.approved_deploy()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.get(f"/api/v1/approvals/{id}", headers=self.h())

                if role == "teamless":
                    self.assertEqual(res.status_code, 404, res.text)
                    continue

                self.assertEqual(res.status_code, 200, res.text)
                self.assertIn(EXECUTED, [e["kind"] for e in res.json()["events"]])

    def test_another_organization_does_not_see_it(self):
        id = self.approved_deploy()
        bob = self.outsider()

        self.assertEqual(
            self.client.get(f"/api/v1/approvals/{id}", headers=self.h(bob)).status_code,
            404,
        )

    def test_the_audit_trail_records_it_for_owners_and_admins(self):
        id = self.approved_deploy()
        found = recorded(self.app, EXECUTED)

        self.assertEqual(len(found), 1, found)
        self.assertEqual(found[0]["payload"]["request"], id)
        self.assertEqual(found[0]["payload"]["outcome"], "ok")
        self.assertTrue(found[0]["payload"]["job"])

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.get("/api/v1/audit-events", headers=self.h())
                expected = 200 if role in ("owner", "admin") else 403

                self.assertEqual(res.status_code, expected, res.text)

                if expected == 200:
                    self.assertIn(EXECUTED, [e["kind"] for e in res.json()["items"]])

    def test_a_token_limited_to_the_app_sees_the_request_not_the_audit_trail(self):
        id = self.approved_deploy()
        self.as_role("owner")
        token = self.token(f"read admin org:{self.org['id']} project:p1 app:a1")

        self.assertEqual(
            self.client.get("/api/v1/audit-events", headers=self.h(token)).status_code,
            403,
        )
        res = self.client.get(f"/api/v1/approvals/{id}", headers=self.h(token))
        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn(EXECUTED, [e["kind"] for e in res.json()["events"]])

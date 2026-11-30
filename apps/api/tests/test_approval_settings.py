"""App settings approvals: a change to a scope, a deploy target or branch protection waits for the people the project's policy resolves to, runs as shown once approved, and is cancelled when what it replaces changed."""

from __future__ import annotations

import unittest

from tests.roles import MANAGERS, ROLES
from tests.test_approval_gate import APPROVE_ROLES, BASE, ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SettingsCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.as_role("maintainer")

    def add_scope(self, token: str | None = None, name: str = "qa"):
        return self.client.post(
            f"{BASE}/scopes",
            json={"name": name, "kind": "web", "criticality": "low"},
            headers=self.h(token),
        )

    def held(self, res) -> str:
        self.assertEqual(res.status_code, 202, res.text)
        body = res.json()
        self.assertEqual(body["message"], f"waiting for approval: {body['approval']}")

        return body["approval"]

    def scope(self, name: str) -> dict | None:
        from app.modules.governance.repositories.approvals import RequestStore

        with self.app.state.db.session() as s:
            return RequestStore(s).scope_of("a1", name)

    def target_named(self, name: str) -> dict | None:
        from app.modules.governance.services.approvals.basis import target_of

        return target_of(self.configs.get(self.registry_id) or {}, name)

    def approve(self, id: str) -> None:
        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")
        self.work()


class HeldSettingsTest(SettingsCase):
    def test_a_new_scope_waits_and_is_added_once_approved(self):
        self.policy("app_settings")
        id = self.held(self.add_scope())
        found = self.request(id, self.bea)

        self.assertEqual(found["kind"], "app_settings")
        self.assertEqual(found["snapshot"]["change"], "scope.create")
        self.assertIsNone(found["snapshot"]["before"])
        self.assertEqual(found["snapshot"]["after"]["name"], "qa")
        self.assertEqual(found["title"], "demo: add scope qa")
        self.assertIsNone(self.scope("qa"))
        self.approve(id)

        self.assertEqual(self.scope("qa")["criticality"], "low")
        self.assertTrue(self.request(id, self.bea)["snapshot"]["outcome"]["ok"])

    def test_without_the_policy_the_scope_is_added(self):
        self.assertEqual(self.add_scope().status_code, 201)
        self.assertIsNotNone(self.scope("qa"))

    def test_a_scope_change_and_removal_run_once_approved(self):
        self.policy("app_settings")
        id = self.held(
            self.client.put(
                f"{BASE}/scopes/dev",
                json={"kind": "web", "criticality": "low"},
                headers=self.h(),
            )
        )
        self.assertEqual(
            self.request(id, self.bea)["snapshot"]["before"]["criticality"], "test"
        )
        self.approve(id)
        self.assertEqual(self.scope("dev")["criticality"], "low")

        id = self.held(self.client.delete(f"{BASE}/scopes/dev", headers=self.h()))
        self.approve(id)
        self.assertIsNone(self.scope("dev"))

    def test_a_deploy_target_change_runs_once_approved(self):
        self.policy("app_settings")
        id = self.held(
            self.client.put(
                f"{BASE}/deploy-targets/mock",
                json={"name": "mock", "kind": "mock", "stages": ["dev"]},
                headers=self.h(),
            )
        )
        found = self.request(id, self.bea)

        self.assertEqual(found["snapshot"]["change"], "target.update")
        self.assertEqual(found["snapshot"]["before"]["kind"], "mock")
        self.assertEqual(found["snapshot"]["after"]["stages"], ["dev"])
        self.approve(id)
        self.assertEqual(self.target_named("mock").get("stages"), ["dev"])

        id = self.held(
            self.client.delete(f"{BASE}/deploy-targets/mock", headers=self.h())
        )
        self.approve(id)
        self.assertIsNone(self.target_named("mock"))

    def test_a_target_the_platform_would_refuse_is_refused_before_any_request(self):
        from app.modules.governance.models import ApprovalRequest

        self.policy("app_settings")
        res = self.client.post(
            f"{BASE}/deploy-targets",
            json={"name": "second", "kind": "mock", "stages": ["dev"]},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 400, res.text)

        with self.app.state.db.session() as s:
            self.assertEqual(s.query(ApprovalRequest).count(), 0)

    def test_branch_protection_waits_and_is_set_once_approved(self):
        self.policy("app_settings")
        id = self.held(
            self.client.put(
                f"{BASE}/protection", json={"enforce": False}, headers=self.h()
            )
        )
        found = self.request(id, self.bea)

        self.assertEqual(found["snapshot"]["change"], "protection.set")
        self.assertIsNone(found["snapshot"]["before"])
        self.assertFalse(found["snapshot"]["after"])
        self.approve(id)
        protection = (self.configs.get(self.registry_id) or {})["gitflow"]["protection"]
        self.assertFalse(protection["enforce"])

    def test_the_expiry_is_seven_days(self):
        from datetime import datetime

        self.policy("app_settings")
        found = self.request(self.held(self.add_scope()), self.bea)
        hours = (
            datetime.fromisoformat(found["expires_at"])
            - datetime.fromisoformat(found["created_at"])
        ).total_seconds() / 3600

        self.assertAlmostEqual(hours, 168, places=1)

    def test_a_rejection_changes_nothing(self):
        self.policy("app_settings")
        id = self.held(self.add_scope())
        self.decide(id, self.bea, "reject")
        self.work()

        self.assertIsNone(self.scope("qa"))


class WhoChangesSettingsTest(SettingsCase):
    def test_each_role_asks_only_with_the_permission_the_setting_needs(self):
        self.policy("app_settings")

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                res = self.add_scope()

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 202), res.text
                )

    def test_each_role_decides_only_when_the_policy_resolves_to_it(self):
        self.policy("app_settings", roles=list(APPROVE_ROLES))

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                id = self.held(self.add_scope(self.bea))
                res = self.decide(id)
                expected = (
                    404 if role == "teamless" else 200 if role in APPROVE_ROLES else 403
                )

                self.assertEqual(res.status_code, expected, res.text)

    def test_the_requester_cannot_approve_while_another_approver_exists(self):
        self.policy("app_settings")
        id = self.held(self.add_scope())

        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")

    def test_the_sole_approver_approves_their_own_change(self):
        self.policy("app_settings", roles=[], member_ids=[self.user_id])
        id = self.held(self.add_scope())

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_an_agent_token_counts_as_its_owner(self):
        self.policy("app_settings")
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release admin", "name": "mcp"},
            headers=self.h(),
        ).json()["token"]
        id = self.held(self.add_scope(token))

        self.assertTrue(self.request(id)["agent"])
        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.bea).status_code, 200)

    def test_a_role_nobody_holds_blocks_the_change(self):
        self.policy("app_settings", roles=["developer"])
        id = self.held(self.add_scope())
        found = self.request(id)

        self.assertEqual(found["approvers"], [])
        self.assertFalse(found["escalated"])
        self.assertEqual(self.decide(id, self.bea).status_code, 403)

    def test_a_project_with_no_team_escalates_to_owners_and_admins(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.get(Project, "p1").team_id = None

        ola = self.person("ola", "Ola", None, "admin")
        self.as_role("owner")
        self.policy("app_settings")
        id = self.held(self.add_scope())

        self.assertTrue(self.request(id)["escalated"])
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, ola).status_code, 200)


class ChangedBasisTest(SettingsCase):
    def make_qa(self) -> None:
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            s.add(Scope(id="scope-qa", app_id="a1", name="qa", kind="web"))

    def test_a_value_changed_meanwhile_cancels_the_request(self):
        self.policy("app_settings")
        id = self.held(self.add_scope())
        self.make_qa()
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("ask again", found["reason"])

    def test_a_value_changed_after_the_approval_runs_nothing(self):
        self.policy("app_settings")
        id = self.held(
            self.client.put(
                f"{BASE}/scopes/dev",
                json={"kind": "web", "criticality": "low"},
                headers=self.h(),
            )
        )
        self.decide(id, self.bea)

        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            s.query(Scope).filter_by(app_id="a1", name="dev").one().criticality = "high"

        self.work()

        self.assertEqual(self.request(id, self.bea)["status"], "cancelled")
        self.assertEqual(self.scope("dev")["criticality"], "high")


class AfterTheChangeTest(SettingsCase):
    def test_a_snapshot_that_fails_after_the_change_keeps_it_done(self):
        self.policy("app_settings")
        id = self.held(
            self.client.put(
                f"{BASE}/deploy-targets/mock",
                json={"name": "mock", "kind": "mock", "stages": ["dev"]},
                headers=self.h(),
            )
        )
        self.patch(
            "app.modules.governance.services.approvals.changes.SnapshotService.take",
            value=lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no clone")),
        )
        self.approve(id)
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "approved")
        self.assertTrue(found["snapshot"]["outcome"]["ok"])
        self.assertEqual(self.target_named("mock").get("stages"), ["dev"])

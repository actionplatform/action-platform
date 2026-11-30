"""Deploy approvals: the scope's policy (not the request) puts the approval step in a deploy, only the people it resolves to decide, the requester only as sole approver, an agent token counts as its owner, and a request ends expired, cancelled when what it showed changes, rejected or approved — running exactly what was shown, on platform targets and on dispatched ones."""

from __future__ import annotations

import json
import unittest
from datetime import timedelta
from unittest import mock

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.context import Check, Run, RunRef
from action_platform.testing.operations import MockOperations, MockTarget
from app.services.jobs.kinds import Kind
from tests.roles import ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1"
APPROVE_ROLES = ("maintainer", "deployer", "developer")


class Pipeline(CIRunner):
    """A CI that starts a run and answers it succeeded."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.started: list[tuple] = []

    def test(self) -> None:
        return None

    def start(self, job, ref, params=None):
        self.started.append((job, ref, params))

        return RunRef(id="7", url="https://ci.example.com/7")

    def run_of(self, job, ref):
        return Run(number=7, status="success", url="https://ci.example.com/7")

    def run(self, job, number):
        return Run(number=7, status="success", url="https://ci.example.com/7")

    def runs(self, job, limit=50):
        return []


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ApprovalCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Project, Team
        from app.repositories.configuration.config_store import ConfigStore
        from app.repositories.releases import ReleaseStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.scopes("edge", criticality="critical")
        self.configs = ConfigStore(self.app.state.db)
        self.configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "mock", "kind": "mock"}]},
            },
        )
        self.target = MockTarget()
        self.target.ops = MockOperations()
        self.patch(
            "action_platform.core.module.load_deploy_targets",
            value=lambda: {"mock": lambda **_: self.target},
        )

        with self.app.state.db.session() as s:
            self.release_id = ReleaseStore(s).ensure("a1", "v1.2.3", "git").id
            s.add(
                Team(
                    id="t-roles",
                    organization_id=self.org["id"],
                    name="Platform",
                    slug="platform",
                )
            )
            s.flush()
            s.get(Project, "p1").team_id = "t-roles"

        for stage in ("prod", "edge", "dev"):
            self.stored(stage, [Check("aws.permissions", True, "ok")])

        self.bea = self.person("bea", "Bea", "maintainer")
        self.caio = self.person("caio", "Caio", "deployer")
        self.as_role("deployer")

    def person(
        self, uid: str, name: str, role: str | None, org_role: str = "member"
    ) -> str:
        """A member with a password, seated in the team with `role` (none: not seated); their session token."""
        from app.core.auth.passwords import hash_password
        from app.core.db.models import Account, Member, TeamMember, User
        from app.services.auth.base import PROVIDER

        with self.app.state.db.session() as s:
            s.add(User(id=uid, name=name, email=f"{uid}@example.com"))
            s.flush()
            s.add(
                Account(
                    id=f"acc-{uid}",
                    account_id=uid,
                    provider_id=PROVIDER,
                    user_id=uid,
                    password=hash_password("password1"),
                )
            )
            s.add(
                Member(
                    id=f"m-{uid}",
                    organization_id=self.org["id"],
                    user_id=uid,
                    role=org_role,
                )
            )

            if role:
                s.add(
                    TeamMember(
                        id=f"tm-{uid}", team_id="t-roles", user_id=uid, role=role
                    )
                )

        res = self.client.post(
            "/api/auth/sign-in",
            json={"email": f"{uid}@example.com", "password": "password1"},
        )
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()["session"]["token"]

    def stored(self, stage: str, checks: list[Check], release_id: str | None = None):
        from app.core.db.models import Release
        from app.repositories.releases import ReadinessStore

        with self.app.state.db.session() as s:
            ReadinessStore(s).done(
                s.get(Release, release_id or self.release_id), stage, checks, "j1"
            )

    def policy(self, action: str, project: str | None = None, **row) -> None:
        from app.core.db.models import Project
        from app.modules.governance.services.approvals import PolicyService

        rules = {
            "email_approvers": True,
            "no_self_approval": row.pop("no_self_approval", True),
        }

        with self.app.state.db.session() as s:
            PolicyService(s).save(
                self.org["id"],
                s.get(Project, project) if project else None,
                rules,
                [
                    {
                        "action": action,
                        "enabled": True,
                        "roles": ["maintainer"],
                        **row,
                    }
                ],
                None,
            )

    def deploy(self, stage: str = "prod", token: str | None = None, **body):
        return self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"stage": stage, "version": "1.2.3", "dry_run": False, **body},
            headers=self.h(token),
        )

    def requested(self, stage: str = "prod", token: str | None = None, **body) -> str:
        res = self.deploy(stage, token, **body)
        self.assertEqual(res.status_code, 202, res.text)
        self.assertIn("approval", res.json(), res.text)
        self.assertEqual(
            res.json()["message"], f"waiting for approval: {res.json()['approval']}"
        )

        return res.json()["approval"]

    def decide(
        self, id: str, token: str | None = None, verb: str = "approve", note=None
    ):
        return self.client.post(
            f"/api/v1/approvals/{id}/{verb}",
            json={"note": note} if note else None,
            headers=self.h(token),
        )

    def request(self, id: str, token: str | None = None) -> dict:
        res = self.client.get(f"/api/v1/approvals/{id}", headers=self.h(token))
        self.assertEqual(res.status_code, 200, res.text)

        return res.json()

    def work(self) -> None:
        from app.core.db.models import DeploymentStep, Job
        from app.core.shared.clock import now
        from app.services.jobs.worker import Worker

        for _ in range(8):
            past = now() - timedelta(seconds=1)

            with self.app.state.db.session() as s:
                for step in s.query(DeploymentStep).filter(
                    DeploymentStep.not_before.is_not(None)
                ):
                    step.not_before = past

                for job in s.query(Job).filter(Job.status == "queued"):
                    job.run_after = past

            Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

    def deployments(self) -> list[dict]:
        return self.client.get(f"{BASE}/deployments", headers=self.h(self.bea)).json()[
            "deployments"
        ]

    def deployment(self) -> dict:
        rows = self.deployments()
        self.assertEqual(len(rows), 1, rows)

        return rows[0]

    def safety(self) -> dict:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            job = s.scalars(select(Job).where(Job.kind == Kind.DEPLOY)).first()

            return json.loads(job.payload)["body"]["safety"]

    def clear(self) -> None:
        from sqlalchemy import delete

        from app.core.db.models import Deployment, Job
        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            s.execute(delete(ApprovalRequest))
            s.execute(delete(Deployment))
            s.execute(delete(Job))


class PolicyDecidesTest(ApprovalCase):
    def test_a_deploy_to_a_scope_whose_policy_requires_approval_waits_without_safety(
        self,
    ):
        self.policy("deploy_high_medium")
        id = self.requested()

        self.assertTrue(self.safety()["manual_approval"])
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")
        self.assertEqual(self.target.ops.calls, [])
        found = self.request(id, self.bea)
        self.assertEqual(found["status"], "pending")
        self.assertEqual([a["user_id"] for a in found["approvers"]], ["bea"])
        self.assertEqual(found["kind"], "deploy")
        self.assertEqual(found["action"], "deploy_high_medium")
        self.assertEqual(found["title"], "demo 1.2.3 → prod")
        self.assertEqual(found["snapshot"]["readiness"]["verdict"], "ok")
        self.assertTrue(found["snapshot"]["dry_run"])
        self.assertEqual(len(found["snapshot"]["deployments"]), 1)
        self.assertIsNotNone(found["opened_at"])

    def test_a_request_sending_manual_approval_false_still_waits(self):
        self.policy("deploy_high_medium")
        self.requested(
            safety={"manual_approval": False, "skip_approval_on_first_deploy": True}
        )

        self.assertTrue(self.safety()["manual_approval"])
        self.assertFalse(self.safety()["skip_approval_on_first_deploy"])
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")

    def test_without_a_policy_the_deploy_runs(self):
        res = self.deploy()

        self.assertEqual(res.status_code, 202)
        self.assertNotIn("approval", res.json())

    def test_each_criticality_answers_to_its_own_row(self):
        self.policy("deploy_critical")

        self.assertNotIn("approval", self.deploy("prod").json())
        self.assertNotIn("approval", self.deploy("dev").json())
        self.assertIn("approval", self.deploy("edge").json())

    def test_a_project_override_decides_for_its_project(self):
        self.policy("deploy_high_medium")
        self.policy("deploy_high_medium", "p1", enabled=False)

        self.assertNotIn("approval", self.deploy().json())

    def test_a_dry_run_never_opens_a_request(self):
        from app.modules.governance.models import ApprovalRequest

        self.policy("deploy_high_medium")
        self.deploy(dry_run=True)

        with self.app.state.db.session() as s:
            self.assertEqual(s.query(ApprovalRequest).count(), 0)

    def test_a_rollback_answers_to_the_rollback_row(self):
        from app.core.db.models import Deployment
        from app.core.shared.clock import now
        from app.repositories.releases import ReleaseStore

        with self.app.state.db.session() as s:
            older = ReleaseStore(s).ensure("a1", "v1.1.0", "git").id
            s.add(
                Deployment(
                    id="live",
                    app_id="a1",
                    target="mock",
                    kind="mock",
                    stage="prod",
                    version="1.2.3",
                    status="success",
                    executor="platform",
                    external_ref="x",
                    finished_at=now(),
                )
            )

        self.stored("prod", [Check("aws.permissions", True, "ok")], older)
        self.policy("rollback", roles=["deployer"])
        res = self.deploy(version="1.1.0")

        self.assertEqual(res.status_code, 202, res.text)
        found = self.request(res.json()["approval"], self.caio)
        self.assertEqual(found["kind"], "rollback")
        self.assertEqual(found["snapshot"]["live_version"], "1.2.3")
        self.assertNotIn("approval", self.deploy(version="1.2.3").json())


class WhoDecidesTest(ApprovalCase):
    def test_each_role_decides_only_when_the_policy_resolves_to_it(self):
        self.policy("deploy_high_medium", roles=list(APPROVE_ROLES))

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                id = self.requested(token=self.caio)
                res = self.decide(id)

                expected = (
                    404 if role == "teamless" else 200 if role in APPROVE_ROLES else 403
                )
                self.assertEqual(res.status_code, expected, res.text)

    def test_owners_and_admins_do_not_see_requests_of_a_project_with_a_team(self):
        self.policy("deploy_high_medium")
        id = self.requested(token=self.caio)
        self.as_role("owner")

        listed = self.client.get("/api/v1/approvals", headers=self.h()).json()
        self.assertEqual(listed["items"], [])
        self.assertEqual(
            self.client.get(f"/api/v1/approvals/{id}", headers=self.h()).status_code,
            404,
        )

    def test_a_project_with_no_team_escalates_to_owners_and_admins(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.get(Project, "p1").team_id = None

        dan = self.person("dan", "Dan", None, "admin")
        self.as_role("owner")
        self.policy("deploy_high_medium")
        id = self.requested()
        found = self.request(id)

        self.assertTrue(found["escalated"])
        self.assertEqual(
            {a["user_id"] for a in found["approvers"]}, {self.user_id, "dan"}
        )
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, dan).status_code, 200)

    def test_the_requester_cannot_approve_while_another_approver_exists(self):
        self.policy("deploy_high_medium", roles=["deployer"])
        id = self.requested()

        res = self.decide(id)
        self.assertEqual(res.status_code, 403)
        self.assertIn("requester", res.text)
        self.assertEqual(self.decide(id, self.caio).json()["status"], "approved")

    def test_the_sole_approver_approves_their_own_request(self):
        self.policy("deploy_high_medium", roles=[], member_ids=[self.user_id])
        id = self.requested()

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_with_the_rule_off_the_requester_approves(self):
        self.policy("deploy_high_medium", roles=["deployer"], no_self_approval=False)
        id = self.requested()

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_an_agent_token_counts_as_its_owner(self):
        self.policy("deploy_high_medium", roles=["deployer"])
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release", "name": "mcp"},
            headers=self.h(),
        ).json()["token"]
        id = self.requested(token=token)
        found = self.request(id)

        self.assertTrue(found["agent"])
        self.assertEqual(found["requested_by"]["user_id"], self.user_id)
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.caio).status_code, 200)

    def test_a_read_only_token_cannot_decide(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read", "name": "ro"},
            headers=self.h(self.bea),
        ).json()["token"]

        self.assertEqual(self.decide(id, token).status_code, 403)

    def test_a_role_nobody_holds_blocks_the_request(self):
        self.policy("deploy_high_medium", roles=["developer"])
        id = self.requested()
        found = self.request(id)

        self.assertEqual(found["approvers"], [])
        self.assertIn("empty_role", found["policy"]["warnings"])
        self.assertEqual(self.decide(id, self.bea).status_code, 403)
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")

    def test_two_approvals_are_needed_when_the_policy_says_so(self):
        self.policy("deploy_high_medium", roles=["maintainer", "deployer"], required=2)
        id = self.requested()

        self.assertEqual(self.decide(id, self.bea).json()["status"], "pending")
        self.assertEqual(self.decide(id, self.bea).status_code, 409)
        self.assertEqual(self.decide(id, self.caio).json()["status"], "approved")

    def test_the_list_counts_and_filters(self):
        self.policy("deploy_high_medium")
        self.requested()

        listed = self.client.get(
            "/api/v1/approvals", params={"status": "pending"}, headers=self.h(self.bea)
        ).json()
        self.assertEqual(listed["counts"], {"pending": 1, "history": 0, "to_decide": 1})
        self.assertEqual(len(listed["items"]), 1)
        mine = self.client.get("/api/v1/approvals", headers=self.h()).json()
        self.assertEqual(mine["counts"]["to_decide"], 0)
        self.assertEqual(len(mine["items"]), 1)
        history = self.client.get(
            "/api/v1/approvals", params={"status": "history"}, headers=self.h(self.bea)
        ).json()
        self.assertEqual(history["items"], [])


class OutcomeTest(ApprovalCase):
    def test_an_approval_runs_what_was_shown(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        found = self.decide(id, self.bea, note="looks good").json()
        self.assertEqual(found["decisions"][0]["note"], "looks good")
        self.work()
        self.assertEqual(self.deployment()["status"], "success")
        self.assertEqual(self.deployment()["version"], "1.2.3")
        events = self.client.get(
            f"{BASE}/deployments/{self.deployment()['id']}/events", headers=self.h()
        ).json()
        approved = next(e for e in events if e["kind"] == "approved")
        self.assertEqual((approved["actor"], approved["detail"]), ("Bea", "looks good"))

    def test_an_approval_before_the_step_is_reached_lets_it_pass(self):
        self.policy("deploy_high_medium")
        id = self.requested()

        self.decide(id, self.bea)
        self.work()
        self.assertEqual(self.deployment()["status"], "success")

    def test_a_rejection_runs_nothing(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        found = self.decide(id, self.bea, "reject", "not today").json()
        self.assertEqual((found["status"], found["reason"]), ("rejected", "not today"))
        self.work()
        self.assertEqual(self.deployment()["status"], "aborted")
        self.assertNotIn("deploy_new", [c for c, _ in self.target.ops.calls])
        self.assertEqual(self.decide(id, self.bea).status_code, 409)

    def test_a_rejection_after_the_new_version_was_deployed_rolls_it_back(self):
        from tests.test_rollout import FirstDeployTest as Canary

        self.policy("deploy_high_medium")
        id = self.requested(strategy="canary", strategy_config=Canary.CONFIG)
        self.work()
        self.assertEqual(self.deployment()["status"], "awaiting_approval")
        self.assertIn("deploy_new", [c for c, _ in self.target.ops.calls])

        self.decide(id, self.bea, "reject")
        self.work()
        self.assertIn("rollback", [c for c, _ in self.target.ops.calls])
        self.assertEqual(self.deployment()["status"], "aborted")

    def test_promote_goes_through_the_request(self):
        self.policy("deploy_high_medium", roles=["deployer"])
        self.requested()
        self.work()
        deployment = self.deployment()["id"]

        res = self.client.post(
            f"{BASE}/deployments/{deployment}/promote", headers=self.h()
        )
        self.assertEqual(res.status_code, 403, res.text)
        res = self.client.post(
            f"{BASE}/deployments/{deployment}/promote", headers=self.h(self.caio)
        )
        self.assertEqual(res.status_code, 202, res.text)
        self.work()
        self.assertEqual(self.deployment()["status"], "success")

    def test_aborting_the_deployment_cancels_the_request(self):
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        self.client.post(
            f"{BASE}/deployments/{self.deployment()['id']}/abort", headers=self.h()
        )
        self.assertEqual(self.request(id)["status"], "cancelled")

    def test_an_expired_request_runs_nothing(self):
        from app.core.shared.clock import now
        from app.modules.governance.models import ApprovalRequest

        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        with self.app.state.db.session() as s:
            s.get(ApprovalRequest, id).expires_at = now() - timedelta(minutes=1)

        self.assertEqual(self.request(id)["status"], "expired")
        self.assertEqual(self.decide(id, self.bea).status_code, 409)
        self.assertEqual(self.deployment()["status"], "aborted")

    def test_the_default_expiry_follows_the_criticality(self):
        from app.modules.governance.models import ApprovalRequest

        self.policy("deploy_high_medium")
        self.policy("deploy_test_low")
        prod = self.requested()
        self.clear()
        self.deploy("prod")
        self.clear()
        dev = self.requested("dev")

        with self.app.state.db.session() as s:
            self.assertIsNone(s.get(ApprovalRequest, prod))
            row = s.get(ApprovalRequest, dev)
            self.assertAlmostEqual(
                (row.expires_at - row.created_at).total_seconds(), 48 * 3600, delta=60
            )

        self.clear()
        high = self.requested()

        with self.app.state.db.session() as s:
            row = s.get(ApprovalRequest, high)
            self.assertAlmostEqual(
                (row.expires_at - row.created_at).total_seconds(), 24 * 3600, delta=60
            )


class ChangeCancelsTest(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.policy("deploy_high_medium")
        self.id = self.requested()
        self.work()

    def assertCancelled(self, why: str) -> None:
        res = self.decide(self.id, self.bea)

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn(why, res.text)
        self.assertEqual(self.request(self.id, self.bea)["status"], "cancelled")
        self.assertEqual(self.deployment()["status"], "aborted")

    def test_a_new_release_cancels_it(self):
        from app.repositories.releases import ReleaseStore

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "v1.3.0", "git")

        self.assertCancelled("a new release")

    def test_a_new_commit_cancels_it(self):
        from app.core.db.models import AppSnapshot
        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            row = s.get(ApprovalRequest, self.id)
            row.snapshot = json.dumps({**json.loads(row.snapshot), "head": "abc1234"})
            s.merge(
                AppSnapshot(
                    registry_id=self.registry_id,
                    data=json.dumps({"commits": [{"sha": "def5678"}]}),
                )
            )

        self.assertCancelled("a new commit")

    def test_a_different_readiness_cancels_it(self):
        self.stored("prod", [Check("aws.permissions", False, "may not deploy")])

        self.assertCancelled("readiness")

    def test_a_readiness_that_finishes_after_it_opened_does_not(self):
        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            row = s.get(ApprovalRequest, self.id)
            snapshot = json.loads(row.snapshot)
            snapshot["readiness"] = {"verdict": "pending", "failing": [], "checks": []}
            row.snapshot = json.dumps(snapshot)

        self.assertEqual(self.decide(self.id, self.bea).json()["status"], "approved")


class FreezeTest(ApprovalCase):
    def test_a_hotfix_during_a_freeze_opens_a_request_from_the_policy(self):
        from app.core.db.models import Release
        from app.core.shared.clock import now
        from app.modules.governance.models import Freeze

        with self.app.state.db.session() as s:
            s.get(Release, self.release_id).shape = "hotfix"
            s.add(
                Freeze(
                    id="f1",
                    organization_id=self.org["id"],
                    name="Night",
                    starts_at=now() - timedelta(hours=1),
                    ends_at=now() + timedelta(hours=1),
                    repeat="none",
                    criticalities=json.dumps(["high", "critical"]),
                    app_ids="[]",
                )
            )

        id = self.requested(reason="checkout is down")
        found = self.request(id, self.bea)

        self.assertTrue(found["policy"]["held_by_freeze"])
        self.assertFalse(found["policy"]["enabled"])
        self.assertEqual([a["user_id"] for a in found["approvers"]], ["bea"])
        self.assertEqual(found["snapshot"]["reason"], "checkout is down")

    def test_a_deploy_the_freeze_does_not_hold_keeps_no_reason(self):
        self.policy("deploy_high_medium")

        id = self.requested(reason="not asked for")

        self.assertIsNone(self.request(id, self.bea)["snapshot"]["reason"])


class FirstDeployTest(ApprovalCase):
    def test_an_approval_the_request_asked_for_and_skipped_on_a_first_deploy_is_cancelled(
        self,
    ):
        from tests.test_rollout import FirstDeployTest as Canary, alone

        self.as_role("maintainer")
        self.target.ops.answer("deploy_new", alone())
        id = self.requested(
            "dev",
            strategy="canary",
            strategy_config=Canary.CONFIG,
            safety={"manual_approval": True, "skip_approval_on_first_deploy": True},
        )
        self.work()

        self.assertEqual(self.request(id)["status"], "cancelled")
        self.assertIn("approval.cancelled", self.events_of(id))

    def events_of(self, id: str) -> list[str]:
        from sqlalchemy import select

        from app.modules.governance.models import ApprovalEvent

        with self.app.state.db.session() as s:
            return [
                e.kind
                for e in s.scalars(
                    select(ApprovalEvent).where(ApprovalEvent.request_id == id)
                )
            ]


class DispatchedTest(ApprovalCase):
    def dispatched(self, run_by: str) -> Pipeline:
        from action_platform.core.config import Config
        from app.services.jobs.handlers import JobHandlers

        target = {
            "name": "pipeline",
            "kind": "pypi",
            "package": "demo",
            "run_by": run_by,
            "stages": ["prod"],
        }
        target.update(
            {"observe": False, "job": "demo/prod", "version_parameter": "TAG"}
            if run_by == "jenkins"
            else {"workflow": "publish.yml"}
        )
        self.configs.set(
            self.registry_id,
            {"project": {"name": "demo"}, "deploy": {"targets": [target]}},
        )
        runner = Pipeline(run_by)

        for patch in (
            mock.patch.object(JobHandlers, "_ci_runners", return_value=[runner]),
            mock.patch.object(Config, "_runner_for", lambda config, spec: runner),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.patch(
            "action_platform.providers.deploy.dispatched.DispatchedTarget._settled",
            value=lambda *_: True,
        )

        return runner

    def check(self, run_by: str) -> None:
        runner = self.dispatched(run_by)
        self.policy("deploy_high_medium")
        id = self.requested()
        self.work()

        self.assertEqual(self.deployment()["status"], "awaiting_approval")
        self.assertEqual(runner.started, [])
        self.decide(id, self.bea)
        self.work()
        self.assertEqual(len(runner.started), 1)
        self.assertIn(
            self.deployment()["status"], ("success", "verified", "unverified")
        )

    def test_a_jenkins_job_the_platform_dispatches_waits_for_the_approval(self):
        self.check("jenkins")

    def test_a_github_actions_workflow_the_platform_dispatches_waits_for_the_approval(
        self,
    ):
        self.check("github_actions")

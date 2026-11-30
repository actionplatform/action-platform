"""Release approvals: a release the policy holds answers with its request and its dry run, only the people the policy resolves to approve it, and an approval runs exactly the release shown, unless its branch moved."""

from __future__ import annotations

import json
import subprocess
import unittest

from tests.roles import RELEASERS, ROLES
from tests.test_approval_gate import APPROVE_ROLES, ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ReleaseCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.git("branch", "feature/9", "main")

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.repo), *args], check=True)

    def release(self, token: str | None = None, **body):
        return self.client.post(
            f"/api/v1/apps/{self.registry_id}/release",
            json={"level": "patch", "dry_run": False, "branch": "feature/9", **body},
            headers=self.h(token),
        )

    def held(self, token: str | None = None) -> str:
        res = self.release(token)
        self.assertEqual(res.status_code, 202, res.text)
        body = res.json()
        self.assertEqual(body["message"], f"waiting for approval: {body['approval']}")

        return body["approval"]

    def tags(self) -> list[str]:
        out = subprocess.run(
            ["git", "-C", str(self.repo), "tag", "--list"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout

        return out.split()

    def commit(self) -> None:
        self.git("checkout", "-q", "feature/9")
        (self.repo / "later.txt").write_text("later\n")
        self.git("add", "later.txt")
        self.git("commit", "-q", "-m", "feat: later")
        self.git("checkout", "-q", "main")

    def snapshot_branch(self, sha: str) -> None:
        from app.core.db.models import AppSnapshot

        with self.app.state.db.session() as s:
            row = s.get(AppSnapshot, self.registry_id)
            data = {"branches": [{"name": "feature/9", "sha": sha}]}

            if row is None:
                s.add(AppSnapshot(registry_id=self.registry_id, data=json.dumps(data)))
            else:
                row.data = json.dumps(data)


class HeldReleaseTest(ReleaseCase):
    def test_a_held_release_answers_with_its_request_and_shows_its_dry_run(self):
        self.policy("release")
        before = self.tags()
        id = self.held()
        self.work()
        found = self.request(id, self.bea)

        self.assertEqual(found["kind"], "release")
        self.assertEqual(found["status"], "pending")
        self.assertIsNotNone(found["opened_at"])
        self.assertEqual(found["snapshot"]["branch"], "feature/9")
        self.assertTrue(found["snapshot"]["sha"])
        self.assertTrue(found["snapshot"]["next"])
        self.assertTrue(found["snapshot"]["dry_run"]["dry_run"])
        self.assertIn(found["snapshot"]["next"], found["title"])
        self.assertEqual(self.tags(), before)

    def test_without_the_policy_the_release_is_a_plain_job(self):
        res = self.release()

        self.assertEqual(res.status_code, 202, res.text)
        self.assertNotIn("approval", res.json())

    def test_a_dry_run_opens_no_request(self):
        from app.modules.governance.models import ApprovalRequest

        self.policy("release")
        self.release(dry_run=True)

        with self.app.state.db.session() as s:
            self.assertEqual(s.query(ApprovalRequest).count(), 0)

    def test_the_expiry_is_48_hours_unless_the_policy_says_otherwise(self):
        from datetime import datetime

        self.policy("release")
        found = self.request(self.held(), self.bea)
        hours = (
            datetime.fromisoformat(found["expires_at"])
            - datetime.fromisoformat(found["created_at"])
        ).total_seconds() / 3600
        self.assertAlmostEqual(hours, 48, places=1)

        self.clear()
        self.policy("release", expires_hours=6)
        found = self.request(self.held(), self.bea)
        hours = (
            datetime.fromisoformat(found["expires_at"])
            - datetime.fromisoformat(found["created_at"])
        ).total_seconds() / 3600
        self.assertAlmostEqual(hours, 6, places=1)


class WhoReleasesTest(ReleaseCase):
    def test_each_role_asks_for_a_release_only_with_app_release(self):
        self.policy("release")

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                res = self.release()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 202), res.text
                )

                if res.status_code == 202:
                    self.assertIn("approval", res.json())

    def test_each_role_decides_only_when_the_policy_resolves_to_it(self):
        self.policy("release", roles=list(APPROVE_ROLES))

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                id = self.held(self.caio)
                self.work()
                res = self.decide(id)
                expected = (
                    404 if role == "teamless" else 200 if role in APPROVE_ROLES else 403
                )

                self.assertEqual(res.status_code, expected, res.text)

    def test_the_requester_cannot_approve_while_another_approver_exists(self):
        self.policy("release", roles=["deployer"])
        id = self.held()
        self.work()

        res = self.decide(id)
        self.assertEqual(res.status_code, 403)
        self.assertIn("requester", res.text)
        self.assertEqual(self.decide(id, self.caio).json()["status"], "approved")

    def test_the_sole_approver_approves_their_own_release(self):
        self.policy("release", roles=[], member_ids=[self.user_id])
        id = self.held()
        self.work()

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_an_agent_token_counts_as_its_owner(self):
        self.policy("release", roles=["deployer"])
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release", "name": "mcp"},
            headers=self.h(),
        ).json()["token"]
        id = self.held(token)
        self.work()
        found = self.request(id)

        self.assertTrue(found["agent"])
        self.assertEqual(found["requested_by"]["user_id"], self.user_id)
        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.caio).status_code, 200)

    def test_a_role_nobody_holds_blocks_the_release(self):
        self.policy("release", roles=["developer"])
        id = self.held()
        found = self.request(id)

        self.assertEqual(found["approvers"], [])
        self.assertIn("empty_role", found["policy"]["warnings"])
        self.assertFalse(found["escalated"])
        self.assertEqual(self.decide(id, self.bea).status_code, 403)

    def test_a_project_with_no_team_escalates_to_owners_and_admins(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.get(Project, "p1").team_id = None

        dan = self.person("dan", "Dan", None, "admin")
        self.as_role("owner")
        self.policy("release")
        id = self.held()
        self.work()
        found = self.request(id)

        self.assertTrue(found["escalated"])
        self.assertEqual(
            {a["user_id"] for a in found["approvers"]}, {self.user_id, "dan"}
        )
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, dan).status_code, 200)


class RunsWhatWasShownTest(ReleaseCase):
    def test_an_approval_releases_the_version_shown(self):
        self.policy("release")
        id = self.held()
        self.work()
        shown = self.request(id, self.bea)["snapshot"]["next"]

        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")
        self.work()
        found = self.request(id, self.bea)

        self.assertTrue(
            found["snapshot"]["outcome"]["ok"], found["snapshot"]["outcome"]
        )
        self.assertEqual(found["snapshot"]["outcome"]["next"], shown)
        self.assertTrue(any(shown in tag for tag in self.tags()), self.tags())

    def test_a_rejection_releases_nothing(self):
        self.policy("release")
        before = self.tags()
        id = self.held()
        self.work()

        self.assertEqual(
            self.decide(id, self.bea, "reject").json()["status"], "rejected"
        )
        self.work()
        self.assertEqual(self.tags(), before)

    def test_a_new_commit_on_the_branch_cancels_the_request(self):
        self.policy("release")
        id = self.held()
        self.work()
        sha = self.request(id, self.bea)["snapshot"]["sha"]
        self.snapshot_branch(sha[:7])

        self.assertEqual(self.request(id, self.bea)["status"], "pending")
        self.snapshot_branch("0000000")
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("new commit", found["reason"])
        self.assertEqual(self.decide(id, self.bea).status_code, 409)

    def test_a_commit_after_the_approval_releases_nothing(self):
        self.policy("release")
        before = self.tags()
        id = self.held()
        self.work()
        self.decide(id, self.bea)
        self.commit()
        self.work()
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("new commit", found["reason"])
        self.assertEqual(self.tags(), before)

    def test_a_request_is_decided_only_once_its_dry_run_is_shown(self):
        self.policy("release")
        id = self.held()

        res = self.decide(id, self.bea)
        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("dry run", res.text)
        self.work()
        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")

    def test_a_snapshot_older_than_the_request_cancels_nothing(self):
        from datetime import timedelta

        from app.core.db.models import AppSnapshot
        from app.core.shared.clock import now

        self.snapshot_branch("0000000")

        with self.app.state.db.session() as s:
            s.get(AppSnapshot, self.registry_id).taken_at = now() - timedelta(hours=1)

        self.policy("release")
        id = self.held()
        self.work()

        self.assertEqual(self.request(id, self.bea)["status"], "pending")


class QueuedWithoutTheGateTest(ReleaseCase):
    def queue_release(self) -> None:
        from app.services.jobs import JobQueue
        from app.services.jobs.kinds import Kind

        JobQueue(self.app.state.db).enqueue(
            Kind.RELEASE,
            {
                "path": f"apps/{self.registry_id}/release",
                "method": "POST",
                "body": {"level": "patch", "dry_run": False, "branch": "feature/9"},
                "registry_id": self.registry_id,
                "organization_id": self.org["id"],
                "app_id": "a1",
                "user_id": self.user_id,
            },
            organization_id=self.org["id"],
            app_id="a1",
        )

    def requests(self) -> list:
        from sqlalchemy import select

        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            rows = list(s.scalars(select(ApprovalRequest)).all())
            s.expunge_all()

            return rows

    def test_a_release_job_the_policy_holds_opens_its_request_and_releases_nothing(
        self,
    ):
        self.policy("release")
        before = self.tags()
        self.queue_release()
        self.work()

        [row] = self.requests()
        found = self.request(row.id, self.bea)
        self.assertEqual(found["status"], "pending")
        self.assertEqual(found["requested_by"]["user_id"], self.user_id)
        self.assertTrue(found["snapshot"]["next"])
        self.assertEqual(self.tags(), before)

    def test_once_approved_it_releases_the_version_shown(self):
        self.policy("release")
        self.queue_release()
        self.work()
        [row] = self.requests()
        shown = self.request(row.id, self.bea)["snapshot"]["next"]

        self.assertEqual(self.decide(row.id, self.bea).status_code, 200)
        self.work()

        self.assertIn(f"v{shown}", self.tags())

    def test_without_the_policy_the_job_releases(self):
        before = self.tags()
        self.queue_release()
        self.work()

        self.assertEqual(self.requests(), [])
        self.assertNotEqual(self.tags(), before)

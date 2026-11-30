"""Merge approvals: a merge into the stable branch the policy holds answers with its request and the pull request's head, only the people the policy resolves to approve it, and an approval merges exactly that head, unless it moved."""

from __future__ import annotations

import json
import unittest

from tests.roles import RELEASERS, ROLES
from tests.test_approval_gate import APPROVE_ROLES, ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

HEAD = "hotfix/9-expiry"


class FakeMerges:
    """The merge service: plans #9 at its current head, merges it when asked."""

    def __init__(self) -> None:
        self.sha = "h1abcdef"
        self.base = "main"
        self.moves_to: str | None = None
        self.merged: list[tuple[int, str]] = []

    def merge(self, id, body, sha=None, base=None):
        result = {
            "number": body.number,
            "url": f"https://github.com/acme/demo/pull/{body.number}",
            "head": HEAD,
            "base": self.base,
            "sha": self.sha,
            "method": "merge",
            "checked_commits": 1,
            "problems": [],
            "notes": [],
            "ok": True,
            "dry_run": body.dry_run,
            "merged": False,
            "merge_sha": None,
        }

        if body.dry_run:
            return result

        from app.services.activity import PullRequestMoved

        if self.moves_to:
            self.sha = self.moves_to

        if (sha and sha != self.sha) or (base and base != self.base):
            raise PullRequestMoved(f"the head of #{body.number} moved")

        self.merged.append((body.number, self.sha))

        return {**result, "merged": True, "merge_sha": "merge9"}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MergeCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.merges = FakeMerges()
        self.patch(
            "app.services.jobs.handlers.MergeService",
            value=lambda *a, **k: self.merges,
        )
        self.imported(9, "main")

    def imported(self, number: int, base: str) -> None:
        from app.core.db.models import PullRequest
        from app.core.shared.clock import now

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id=f"pr-{number}",
                    app_id="a1",
                    number=number,
                    title="fix: expiry",
                    url=f"https://github.com/acme/demo/pull/{number}",
                    head=HEAD,
                    base=base,
                    state="open",
                    created_at=now(),
                    updated_at=now(),
                    source="github",
                )
            )

    def merge(self, token: str | None = None, number: int = 9, **body):
        return self.client.post(
            f"/api/v1/apps/{self.registry_id}/merge",
            json={"number": number, "dry_run": False, **body},
            headers=self.h(token),
        )

    def held(self, token: str | None = None, number: int = 9) -> str:
        res = self.merge(token, number)
        self.assertEqual(res.status_code, 202, res.text)
        body = res.json()
        self.assertEqual(body["message"], f"waiting for approval: {body['approval']}")

        return body["approval"]

    def snapshot_head(self, sha: str) -> None:
        from app.core.db.models import AppSnapshot

        with self.app.state.db.session() as s:
            row = s.get(AppSnapshot, self.registry_id)
            data = json.dumps({"branches": [{"name": HEAD, "sha": sha}]})

            if row is None:
                s.add(AppSnapshot(registry_id=self.registry_id, data=data))
            else:
                row.data = data


class HeldMergeTest(MergeCase):
    def test_a_held_merge_answers_with_its_request_and_shows_the_head(self):
        self.policy("merge")
        id = self.held()
        self.work()
        found = self.request(id, self.bea)

        self.assertEqual(found["kind"], "merge")
        self.assertEqual(found["status"], "pending")
        self.assertEqual(found["title"], "demo #9 → main")
        self.assertEqual(found["snapshot"]["number"], 9)
        self.assertEqual(found["snapshot"]["sha"], "h1abcdef")
        self.assertEqual(found["snapshot"]["head"], HEAD)
        self.assertEqual(self.merges.merged, [])

    def test_a_merge_into_another_branch_is_not_held(self):
        self.imported(10, "develop")
        self.policy("merge")
        res = self.merge(number=10)

        self.assertEqual(res.status_code, 202, res.text)
        self.assertNotIn("approval", res.json())

    def test_without_the_policy_the_merge_runs(self):
        res = self.merge()

        self.assertNotIn("approval", res.json())
        self.work()
        self.assertEqual(self.merges.merged, [(9, "h1abcdef")])

    def test_a_pull_request_not_imported_is_held_by_its_job(self):
        self.policy("merge")
        res = self.merge(number=11)

        self.assertNotIn("approval", res.json())
        self.work()
        from app.modules.governance.models import ApprovalRequest

        with self.app.state.db.session() as s:
            row = s.query(ApprovalRequest).one()
            self.assertEqual(row.kind, "merge")
            self.assertEqual(row.requested_via, "web")
            self.assertIsNotNone(row.opened_at)
            self.assertEqual(row.requested_by, self.user_id)

        self.assertEqual(self.merges.merged, [])

    def test_a_held_pull_request_retargeted_away_from_main_merges_without_one(self):
        self.policy("merge")
        id = self.held()
        self.merges.base = "develop"
        self.work()

        self.assertEqual(self.request(id, self.bea)["status"], "cancelled")
        self.assertEqual(len(self.merges.merged), 1)


class WhoMergesTest(MergeCase):
    def test_each_role_asks_for_a_merge_only_with_app_release(self):
        self.policy("merge")

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                res = self.merge()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 202), res.text
                )

                if res.status_code == 202:
                    self.assertIn("approval", res.json())

    def test_each_role_decides_only_when_the_policy_resolves_to_it(self):
        self.policy("merge", roles=list(APPROVE_ROLES))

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
        self.policy("merge", roles=["deployer"])
        id = self.held()
        self.work()

        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, self.caio).json()["status"], "approved")

    def test_the_sole_approver_approves_their_own_merge(self):
        self.policy("merge", roles=[], member_ids=[self.user_id])
        id = self.held()
        self.work()

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_an_agent_token_counts_as_its_owner(self):
        self.policy("merge", roles=["deployer"])
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release", "name": "mcp"},
            headers=self.h(),
        ).json()["token"]
        id = self.held(token)
        self.work()

        self.assertTrue(self.request(id)["agent"])
        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.caio).status_code, 200)

    def test_a_role_nobody_holds_blocks_the_merge(self):
        self.policy("merge", roles=["developer"])
        id = self.held()
        self.work()
        found = self.request(id)

        self.assertEqual(found["approvers"], [])
        self.assertFalse(found["escalated"])
        self.assertEqual(self.decide(id, self.bea).status_code, 403)

    def test_a_project_with_no_team_escalates_to_owners_and_admins(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.get(Project, "p1").team_id = None

        dan = self.person("dan", "Dan", None, "admin")
        self.as_role("owner")
        self.policy("merge")
        id = self.held()
        self.work()

        self.assertTrue(self.request(id)["escalated"])
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, dan).status_code, 200)


class MergesWhatWasShownTest(MergeCase):
    def test_an_approval_merges_the_head_shown(self):
        self.policy("merge")
        id = self.held()
        self.work()
        self.decide(id, self.bea)
        self.work()
        found = self.request(id, self.bea)

        self.assertEqual(self.merges.merged, [(9, "h1abcdef")])
        self.assertTrue(found["snapshot"]["outcome"]["merged"])

    def test_a_new_head_cancels_the_pending_request(self):
        self.policy("merge")
        id = self.held()
        self.work()
        self.snapshot_head("h1abcde")
        self.assertEqual(self.request(id, self.bea)["status"], "pending")
        self.snapshot_head("h2fffff")
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("head of #9 moved", found["reason"])

    def test_a_head_moved_after_the_approval_merges_nothing(self):
        self.policy("merge")
        id = self.held()
        self.work()
        self.decide(id, self.bea)
        self.merges.sha = "h2fffff"
        self.work()

        self.assertEqual(self.request(id, self.bea)["status"], "cancelled")
        self.assertEqual(self.merges.merged, [])

    def test_a_rejection_merges_nothing(self):
        self.policy("merge")
        id = self.held()
        self.work()
        self.decide(id, self.bea, "reject")
        self.work()

        self.assertEqual(self.merges.merged, [])

    def test_a_head_moved_while_merging_merges_nothing(self):
        self.policy("merge")
        id = self.held()
        self.work()
        self.decide(id, self.bea)
        self.merges.moves_to = "h3fffff"
        self.work()
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("moved", found["reason"])
        self.assertEqual(self.merges.merged, [])
        self.assertNotIn("approval.executed", [e["kind"] for e in found["events"]])

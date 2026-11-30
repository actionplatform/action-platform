"""Team membership approvals: adding a member, changing a team role, removing one and giving a project to a team wait for the people the policy resolves to, run as shown once approved, and are cancelled when what they replace changed."""

from __future__ import annotations

import unittest

from tests.roles import ROLES
from tests.test_approval_gate import APPROVE_ROLES, ApprovalCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TEAM = "/api/v1/teams/t-roles/members"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TeamCase(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.dan = self.person("dan", "Dan", None)
        self.as_role("maintainer")

    def add(self, token: str | None = None, user_id: str = "dan", role="developer"):
        return self.client.post(
            TEAM, json={"user_id": user_id, "role": role}, headers=self.h(token)
        )

    def held(self, res) -> str:
        self.assertEqual(res.status_code, 202, res.text)
        body = res.json()
        self.assertEqual(body["message"], f"waiting for approval: {body['approval']}")

        return body["approval"]

    def role_of(self, user_id: str) -> str | None:
        from app.core.db.models import TeamMember

        with self.app.state.db.session() as s:
            row = (
                s.query(TeamMember)
                .filter_by(team_id="t-roles", user_id=user_id)
                .one_or_none()
            )

            return row.role if row is not None else None

    def seat(self, user_id: str, role: str) -> None:
        from app.core.db.models import TeamMember

        with self.app.state.db.session() as s:
            s.add(
                TeamMember(
                    id=f"tm-x-{user_id}", team_id="t-roles", user_id=user_id, role=role
                )
            )


class HeldTeamChangeTest(TeamCase):
    def test_adding_a_member_waits_and_shows_the_change(self):
        self.policy("team_membership")
        id = self.held(self.add())
        found = self.request(id, self.bea)

        self.assertEqual(found["kind"], "team_membership")
        self.assertIsNone(found["project"])
        self.assertEqual(found["team"]["id"], "t-roles")
        self.assertEqual(found["snapshot"]["change"], "team.add")
        self.assertIsNone(found["snapshot"]["before"])
        self.assertEqual(found["snapshot"]["after"], "developer")
        self.assertEqual(found["snapshot"]["member"]["name"], "Dan")
        self.assertIsNone(self.role_of("dan"))

    def test_without_the_policy_the_member_is_added(self):
        self.assertEqual(self.add().status_code, 201)
        self.assertEqual(self.role_of("dan"), "developer")

    def test_the_expiry_is_seven_days(self):
        from datetime import datetime

        self.policy("team_membership")
        found = self.request(self.held(self.add()), self.bea)
        hours = (
            datetime.fromisoformat(found["expires_at"])
            - datetime.fromisoformat(found["created_at"])
        ).total_seconds() / 3600

        self.assertAlmostEqual(hours, 168, places=1)

    def test_each_change_runs_once_approved(self):
        self.policy("team_membership")

        id = self.held(self.add())
        self.decide(id, self.bea)
        self.work()
        self.assertEqual(self.role_of("dan"), "developer")
        self.assertTrue(self.request(id, self.bea)["snapshot"]["outcome"]["ok"])

        id = self.held(
            self.client.put(f"{TEAM}/dan", json={"role": "deployer"}, headers=self.h())
        )
        self.assertEqual(self.request(id, self.bea)["snapshot"]["before"], "developer")
        self.decide(id, self.bea)
        self.work()
        self.assertEqual(self.role_of("dan"), "deployer")

        id = self.held(self.client.delete(f"{TEAM}/dan", headers=self.h()))
        self.assertEqual(
            self.request(id, self.bea)["snapshot"]["change"], "team.remove"
        )
        self.decide(id, self.bea)
        self.work()
        self.assertIsNone(self.role_of("dan"))

    def test_a_role_change_of_someone_outside_the_team_is_refused(self):
        self.policy("team_membership")
        res = self.client.put(
            f"{TEAM}/dan", json={"role": "deployer"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 400, res.text)

    def test_a_rejection_changes_nothing(self):
        self.policy("team_membership")
        id = self.held(self.add())
        self.decide(id, self.bea, "reject")
        self.work()

        self.assertIsNone(self.role_of("dan"))


class WhoChangesTeamsTest(TeamCase):
    def test_each_role_asks_for_a_change_only_when_it_manages_the_team(self):
        self.policy("team_membership")

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                res = self.add()
                expected = 202 if role in ("owner", "admin", "maintainer") else 403

                self.assertEqual(res.status_code, expected, res.text)

    def test_each_role_decides_only_when_the_policy_resolves_to_it(self):
        self.policy("team_membership", roles=list(APPROVE_ROLES))

        for role in ROLES:
            with self.subTest(role=role):
                self.clear()
                self.as_role(role)
                id = self.held(self.add(self.bea))
                res = self.decide(id)

                self.assertEqual(
                    res.status_code, 200 if role in APPROVE_ROLES else 403, res.text
                )

    def test_the_requester_cannot_approve_while_another_approver_exists(self):
        self.policy("team_membership")
        id = self.held(self.add())

        res = self.decide(id)
        self.assertEqual(res.status_code, 403)
        self.assertIn("requester", res.text)
        self.assertEqual(self.decide(id, self.bea).json()["status"], "approved")

    def test_the_sole_approver_approves_their_own_change(self):
        self.policy("team_membership", roles=[], member_ids=[self.user_id])
        id = self.held(self.add())

        self.assertEqual(self.decide(id).json()["status"], "approved")

    def test_an_agent_token_counts_as_its_owner(self):
        self.policy("team_membership")
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release admin", "name": "mcp"},
            headers=self.h(),
        ).json()["token"]
        id = self.held(self.add(token))
        found = self.request(id)

        self.assertTrue(found["agent"])
        self.assertEqual(found["requested_by"]["user_id"], self.user_id)
        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.bea).status_code, 200)

    def test_a_role_nobody_holds_blocks_the_change(self):
        self.policy("team_membership", roles=["developer"])
        id = self.held(self.add())
        found = self.request(id)

        self.assertEqual(found["approvers"], [])
        self.assertFalse(found["escalated"])
        self.assertIn("empty_role", found["policy"]["warnings"])
        self.assertEqual(self.decide(id, self.bea).status_code, 403)

    def test_a_project_with_no_team_escalates_its_team_assignment(self):
        from app.core.db.models import Project

        with self.app.state.db.session() as s:
            s.get(Project, "p1").team_id = None

        ola = self.person("ola", "Ola", None, "admin")
        self.as_role("owner")
        self.policy("team_membership")
        id = self.held(
            self.client.put(
                "/api/v1/projects/p1/team",
                json={"team_id": "t-roles"},
                headers=self.h(),
            )
        )
        found = self.request(id)

        self.assertTrue(found["escalated"])
        self.assertEqual(found["project"]["id"], "p1")
        self.assertEqual(
            {a["user_id"] for a in found["approvers"]}, {self.user_id, "ola"}
        )
        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, ola).status_code, 200)
        self.work()

        with self.app.state.db.session() as s:
            self.assertEqual(s.get(Project, "p1").team_id, "t-roles")


class ChangedBasisTest(TeamCase):
    def test_a_member_added_meanwhile_cancels_the_request(self):
        self.policy("team_membership")
        id = self.held(self.add())
        self.seat("dan", "viewer")
        found = self.request(id, self.bea)

        self.assertEqual(found["status"], "cancelled")
        self.assertIn("ask again", found["reason"])

    def test_a_change_after_the_approval_runs_nothing(self):
        self.policy("team_membership")
        id = self.held(self.add())
        self.decide(id, self.bea)
        self.seat("dan", "viewer")
        self.work()

        self.assertEqual(self.request(id, self.bea)["status"], "cancelled")
        self.assertEqual(self.role_of("dan"), "viewer")


class TeamNoticeTest(TeamCase):
    def test_a_token_without_the_admin_scope_cannot_decide_a_team_change(self):
        self.policy("team_membership")
        id = self.held(self.add())
        token = self.client.post(
            "/api/v1/tokens",
            json={"scope": "read write release", "name": "ci"},
            headers=self.h(self.bea),
        ).json()["token"]

        self.assertEqual(self.decide(id, token).status_code, 403)
        self.assertEqual(self.decide(id, self.bea).status_code, 200)

    def test_the_approver_email_names_the_team_the_member_and_the_change(self):
        from tests.test_approval_notices import Outbox

        outbox = Outbox()
        self.setenv("AP_PUBLIC_URL", "https://ap.example.com")
        self.patch(
            "app.modules.governance.services.approvals.notices.mailer_from_env",
            value=lambda env: outbox,
        )
        self.policy("team_membership")
        self.held(self.add())
        self.work()
        mail = next(m for m in outbox.sent if m.to == "bea@example.com")

        self.assertIn("Add Dan to Platform as developer", mail.subject)
        self.assertIn("team.add", mail.text)
        self.assertIn("member Dan", mail.text)
        self.assertIn("Now: none · after: developer", mail.text)

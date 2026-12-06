"""Approval policies: who each action resolves to (team roles and members of the team owning the project, the organization's owners and admins only for a project with no team), the warnings a policy shows, who saves the organization's policy and a project's override."""

from __future__ import annotations

import unittest

from app.modules.governance.services.approvals import (
    Person,
    Rule,
    eligible,
    may_decide,
    resolve,
)
from tests.roles import MANAGERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

ROSTER = [
    Person("m1", "Maria", None, "maintainer"),
    Person("m2", "Marco", None, "maintainer"),
    Person("d1", "Dora", None, "deployer"),
    Person("v1", "Vera", None, "viewer"),
]
ADMINS = [Person("o1", "Olga", None, "owner"), Person("a1", "Abel", None, "admin")]


def rule(*roles: str, members: tuple[str, ...] = (), required: int = 1) -> Rule:
    return Rule(True, required, tuple(roles), members)


class ResolveTest(unittest.TestCase):
    def test_team_roles_resolve_to_the_team_members_holding_them(self):
        found = resolve(rule("maintainer"), "t", ROSTER, ADMINS)

        self.assertEqual(found.ids, ["m2", "m1"])
        self.assertFalse(found.escalated)
        self.assertEqual(found.warnings, [])
        self.assertEqual(found.approvers[0].rules, ("team_role:maintainer",))

    def test_a_member_of_the_team_can_be_named_alone(self):
        found = resolve(rule(members=("d1",)), "t", ROSTER, ADMINS)

        self.assertEqual(found.ids, ["d1"])
        self.assertEqual(found.approvers[0].rules, ("member:d1",))

    def test_owners_and_admins_do_not_approve_a_project_with_a_team(self):
        found = resolve(
            rule("maintainer", "deployer", "developer"), "t", ROSTER, ADMINS
        )

        self.assertNotIn("o1", found.ids)
        self.assertNotIn("a1", found.ids)

    def test_a_viewer_never_approves(self):
        found = resolve(rule("viewer", members=("v1",)), "t", ROSTER, ADMINS)

        self.assertEqual(found.ids, [])
        self.assertEqual([w.code for w in found.warnings], ["not_in_team"])

    def test_a_project_with_no_team_escalates_to_owners_and_admins(self):
        found = resolve(rule("maintainer"), None, [], ADMINS)

        self.assertTrue(found.escalated)
        self.assertEqual(found.ids, ["o1", "a1"])
        self.assertEqual(found.warnings[0].code, "escalated")
        self.assertIn("escalates", found.text(1))

    def test_a_role_nobody_holds_escalates_nowhere(self):
        found = resolve(rule("developer"), "t", ROSTER, ADMINS)

        self.assertEqual(found.ids, [])
        self.assertEqual([w.code for w in found.warnings], ["empty_role"])
        self.assertEqual(found.warnings[0].role, "developer")
        self.assertIn("stay blocked", found.text(1))

    def test_no_approver_selected_is_a_warning(self):
        found = resolve(rule(), "t", ROSTER, ADMINS)

        self.assertEqual([w.code for w in found.warnings], ["no_approver"])

    def test_more_approvals_than_people_is_a_warning(self):
        found = resolve(rule("deployer", required=2), "t", ROSTER, ADMINS)

        self.assertEqual([w.code for w in found.warnings], ["required_exceeds"])
        self.assertIn("Needs 2 approvals but only 1", found.text(2))

    def test_the_text_names_who_it_resolves_to(self):
        found = resolve(rule("maintainer"), "t", ROSTER, ADMINS)

        self.assertEqual(found.text(1), "Resolves to 2 people: Marco, Maria.")


class DecideTest(unittest.TestCase):
    def test_only_a_resolved_approver_decides(self):
        self.assertFalse(may_decide("x", "r", ["a", "b"], True)[0])
        self.assertTrue(may_decide("a", "r", ["a", "b"], True)[0])

    def test_the_requester_does_not_approve_their_own_request_when_another_can(self):
        ok, why = may_decide("a", "a", ["a", "b"], True)

        self.assertFalse(ok)
        self.assertIn("requester", why)
        self.assertEqual(eligible("a", ["a", "b"], True), ["b"])

    def test_the_sole_approver_approves_their_own_request(self):
        self.assertTrue(may_decide("a", "a", ["a"], True)[0])

    def test_with_the_rule_off_the_requester_approves(self):
        self.assertTrue(may_decide("a", "a", ["a", "b"], False)[0])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PolicyCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Member, Project, Team, TeamMember, User

        self.register()

        with self.app.state.db.session() as s:
            s.add(
                Team(
                    id="t-roles",
                    organization_id=self.org["id"],
                    name="Platform",
                    slug="platform",
                )
            )
            s.add(
                Project(
                    id="p2", organization_id=self.org["id"], name="Loose", slug="loose"
                )
            )
            s.flush()
            s.get(Project, "p1").team_id = "t-roles"

            for uid, name, role in (
                ("bea", "Bea", "maintainer"),
                ("caio", "Caio", "deployer"),
            ):
                s.add(User(id=uid, name=name, email=f"{uid}@example.com"))
                s.flush()
                s.add(
                    Member(
                        id=f"m-{uid}",
                        organization_id=self.org["id"],
                        user_id=uid,
                        role="member",
                    )
                )
                s.add(
                    TeamMember(
                        id=f"tm-{uid}", team_id="t-roles", user_id=uid, role=role
                    )
                )

        self.as_role("owner")

    def get(self, project: str | None = None):
        return self.client.get(
            "/api/v1/approval-policies",
            params={"project": project} if project else None,
            headers=self.h(),
        )

    def put(self, body: dict, project: str | None = None):
        return self.client.put(
            "/api/v1/approval-policies",
            params={"project": project} if project else None,
            json=body,
            headers=self.h(),
        )

    def preview(self, project: str | None = None) -> dict:
        res = self.client.get(
            "/api/v1/approval-policies/preview",
            params={"project": project} if project else None,
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)

        return {
            p["project_id"]: {a["action"]: a for a in p["actions"]}
            for p in res.json()["items"]
        }


class ReadTest(PolicyCase):
    def test_nothing_saved_holds_nothing_and_says_which_actions_are_enforced(self):
        res = self.get()

        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["source"], "default")
        self.assertTrue(all(not a["enabled"] for a in body["actions"]))
        enforced = {a["action"] for a in body["actions"] if a["enforced"]}
        self.assertEqual(
            enforced,
            {
                "deploy_critical",
                "deploy_high_medium",
                "deploy_test_low",
                "rollback",
                "release",
                "merge",
                "team_membership",
                "app_settings",
                "repo_settings",
            },
        )
        self.assertEqual(
            body["rules"], {"email_approvers": True, "no_self_approval": True}
        )

    def test_every_member_reads_the_organization_policy_and_a_project_they_reach(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                self.assertEqual(self.get().status_code, 200)
                self.assertEqual(
                    self.get("p1").status_code, self.expected(role, ROLES[:-1])
                )


class SaveTest(PolicyCase):
    CRITICAL = {
        "actions": [
            {"action": "deploy_critical", "enabled": True, "roles": ["maintainer"]}
        ]
    }

    def test_only_owners_and_admins_save_the_organization_policy(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.put(self.CRITICAL)

                self.assertEqual(
                    res.status_code,
                    200 if role in ("owner", "admin") else 403,
                    res.text,
                )

    def test_a_project_override_takes_project_manage_there(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.put(self.CRITICAL, "p1")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS), res.text
                )

    def test_a_project_follows_the_organization_until_it_has_its_own(self):
        self.put(self.CRITICAL)
        self.assertEqual(self.get("p1").json()["source"], "organization")

        res = self.put(
            {
                "actions": [
                    {"action": "rollback", "enabled": True, "roles": ["deployer"]}
                ]
            },
            "p1",
        )
        body = res.json()
        rows = {a["action"]: a for a in body["actions"]}
        self.assertEqual(body["source"], "project")
        self.assertTrue(rows["deploy_critical"]["enabled"])
        self.assertEqual(rows["rollback"]["roles"], ["deployer"])
        self.assertFalse(
            {a["action"]: a for a in self.get().json()["actions"]}["rollback"][
                "enabled"
            ]
        )

        res = self.client.delete(
            "/api/v1/approval-policies", params={"project": "p1"}, headers=self.h()
        )
        self.assertEqual(res.status_code, 204)
        self.assertEqual(self.get("p1").json()["source"], "organization")

    def test_saving_keeps_the_actions_left_out_and_the_rules_sent(self):
        self.put(self.CRITICAL)
        body = self.put(
            {
                "rules": {"email_approvers": False, "no_self_approval": True},
                "actions": [],
            }
        ).json()

        self.assertTrue(
            {a["action"]: a for a in body["actions"]}["deploy_critical"]["enabled"]
        )
        self.assertFalse(body["rules"]["email_approvers"])

    def test_a_viewer_role_or_four_approvals_are_refused(self):
        for row in (
            {"action": "deploy_critical", "roles": ["viewer"]},
            {"action": "deploy_critical", "required": 4},
            {"action": "deploy_critical", "required": 0},
            {"action": "nothing"},
        ):
            with self.subTest(row=row):
                self.assertEqual(self.put({"actions": [row]}).status_code, 422)

    def test_an_approver_must_be_in_the_project_team(self):
        res = self.put(
            {"actions": [{"action": "deploy_critical", "member_ids": [self.user_id]}]},
            "p1",
        )

        self.assertEqual(res.status_code, 400, res.text)

        res = self.put(
            {"actions": [{"action": "deploy_critical", "member_ids": ["bea"]}]}, "p1"
        )
        self.assertEqual(res.status_code, 200, res.text)

    def test_an_organization_approver_must_be_a_member(self):
        res = self.put(
            {"actions": [{"action": "deploy_critical", "member_ids": ["ghost"]}]}
        )

        self.assertEqual(res.status_code, 400, res.text)


class PreviewTest(PolicyCase):
    def test_a_project_with_a_team_resolves_to_its_roles(self):
        self.put(
            {
                "actions": [
                    {
                        "action": "deploy_critical",
                        "enabled": True,
                        "roles": ["maintainer", "deployer"],
                    }
                ]
            }
        )
        found = self.preview("p1")["p1"]["deploy_critical"]

        self.assertEqual([a["name"] for a in found["approvers"]], ["Bea", "Caio"])
        self.assertEqual(found["text"], "Resolves to 2 people: Bea, Caio.")
        self.assertEqual(found["warnings"], [])

    def test_a_project_with_no_team_escalates(self):
        found = self.preview("p2")["p2"]["deploy_critical"]

        self.assertTrue(found["escalated"])
        self.assertEqual([a["user_id"] for a in found["approvers"]], [self.user_id])
        self.assertEqual(found["warnings"][0]["code"], "escalated")

    def test_an_empty_role_and_too_many_approvals_warn(self):
        self.put(
            {
                "actions": [
                    {"action": "deploy_critical", "roles": ["developer"]},
                    {"action": "rollback", "roles": ["deployer"], "required": 2},
                    {"action": "release", "roles": []},
                ]
            }
        )
        found = self.preview("p1")["p1"]

        self.assertEqual(
            [w["code"] for w in found["deploy_critical"]["warnings"]], ["empty_role"]
        )
        self.assertEqual(
            [w["code"] for w in found["rollback"]["warnings"]], ["required_exceeds"]
        )
        self.assertEqual(
            [w["code"] for w in found["release"]["warnings"]], ["no_approver"]
        )

    def test_the_sole_approver_is_flagged(self):
        self.put({"actions": [{"action": "deploy_critical", "roles": ["deployer"]}]})

        self.assertTrue(self.preview("p1")["p1"]["deploy_critical"]["sole_approver"])

    def test_without_a_project_every_project_the_caller_reaches(self):
        self.assertEqual(set(self.preview()), {"p1", "p2"})
        self.as_role("maintainer")
        self.assertEqual(set(self.preview()), {"p1"})

    def test_a_teamless_member_previews_nothing(self):
        self.as_role("teamless")

        self.assertEqual(self.preview(), {})
        res = self.client.get(
            "/api/v1/approval-policies/preview",
            params={"project": "p1"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 404)

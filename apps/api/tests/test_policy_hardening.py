"""A project's approval policy can only harden the organization's: saving one that relaxes it is refused naming each field, and what applies is the organization's policy merged with the override, the stricter value of each field winning, so a stored override never weakens the organization's, even one saved before the rule or made stricter since."""

from __future__ import annotations

import unittest

from tests.roles import MANAGERS, ROLES
from tests.test_approval_gate import ApprovalCase
from tests.test_approval_policies import PolicyCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


def row(action: str = "release", **values) -> dict:
    return {
        "action": action,
        "enabled": True,
        "required": 1,
        "roles": ["maintainer"],
        "member_ids": [],
        "expires_hours": None,
        **values,
    }


class HardeningCase(PolicyCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Member, TeamMember, User

        with self.app.state.db.session() as s:
            s.add(User(id="dora", name="Dora", email="dora@example.com"))
            s.flush()
            s.add(
                Member(
                    id="m-dora",
                    organization_id=self.org["id"],
                    user_id="dora",
                    role="member",
                )
            )
            s.add(
                TeamMember(
                    id="tm-dora", team_id="t-roles", user_id="dora", role="developer"
                )
            )

    def organization(self, *rows: dict, **rules) -> None:
        res = self.put(
            {
                "rules": {"email_approvers": True, "no_self_approval": True, **rules},
                "actions": list(rows),
            }
        )
        self.assertEqual(res.status_code, 200, res.text)

    def stored(self, rules: dict | None = None, **actions: dict) -> None:
        """An override saved as it is, without the check: one saved before the rule."""
        from app.modules.governance.repositories.approvals import PolicyStore

        with self.app.state.db.session() as s:
            PolicyStore(s).save(
                self.org["id"],
                "p1",
                {"email_approvers": True, "no_self_approval": True, **(rules or {})},
                {
                    a: {k: v for k, v in r.items() if k != "action"}
                    for a, r in actions.items()
                },
                None,
            )

    def effective(self):
        from app.modules.governance.services.approvals import PolicyService

        with self.app.state.db.session() as s:
            return PolicyService(s).effective(self.org["id"], "p1")

    def approvers(self, action: str = "release") -> list[str]:
        return [a["user_id"] for a in self.preview("p1")["p1"][action]["approvers"]]

    def refused(self, body: dict, *fields: str) -> str:
        res = self.put(body, "p1")
        self.assertEqual(res.status_code, 422, res.text)

        for field in fields:
            self.assertIn(field, res.text)

        return res.text


class RefusedTest(HardeningCase):
    def setUp(self):
        super().setUp()
        self.organization(
            row(required=2, roles=["maintainer", "deployer"], expires_hours=12),
            row("merge", roles=["maintainer"]),
        )

    def test_turning_off_an_action_the_organization_holds(self):
        self.refused({"actions": [row(enabled=False)]}, "release.enabled")

    def test_fewer_approvals(self):
        self.refused(
            {"actions": [row(roles=["maintainer"], expires_hours=12)]},
            "release.required",
        )

    def test_a_longer_expiry(self):
        self.refused(
            {"actions": [row(required=2, expires_hours=24)]}, "release.expires_hours"
        )
        self.refused(
            {"actions": [row(required=2, expires_hours=None)]}, "release.expires_hours"
        )
        self.refused(
            {"actions": [row("merge", expires_hours=72)]}, "merge.expires_hours"
        )

    def test_rules_the_organization_has_on(self):
        self.refused(
            {
                "rules": {"email_approvers": False, "no_self_approval": False},
                "actions": [],
            },
            "rules.no_self_approval",
            "rules.email_approvers",
        )

    def test_an_approver_role_the_organization_does_not_name(self):
        self.refused(
            {"actions": [row(required=2, roles=["developer"], expires_hours=12)]},
            "release.roles",
            "developer",
        )

    def test_a_member_the_organization_does_not_resolve_to(self):
        self.refused(
            {
                "actions": [
                    row(required=2, roles=[], member_ids=["dora"], expires_hours=12)
                ]
            },
            "release.member_ids",
            "dora",
        )

    def test_every_relaxing_field_is_named_at_once(self):
        text = self.refused(
            {
                "rules": {"email_approvers": True, "no_self_approval": False},
                "actions": [
                    row(required=1, roles=["developer"], expires_hours=48),
                    row("merge", enabled=False),
                ],
            },
            "rules.no_self_approval",
            "release.required",
            "release.expires_hours",
            "release.roles",
            "merge.enabled",
        )
        self.assertNotIn("email_approvers", text)

    def test_nothing_is_saved_when_refused(self):
        self.refused({"actions": [row(enabled=False)]}, "release.enabled")

        self.assertEqual(self.get("p1").json()["source"], "organization")

    def test_each_role_is_refused_or_cannot_save_at_all(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.put({"actions": [row(enabled=False)]}, "p1")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 422), res.text
                )

    def test_a_token_limited_to_the_project_is_refused_the_same(self):
        token = self.token("read write release admin project:p1")
        res = self.client.put(
            "/api/v1/approval-policies",
            params={"project": "p1"},
            json={"actions": [row(enabled=False)]},
            headers=self.h(token),
        )

        self.assertEqual(res.status_code, 422, res.text)

    def test_another_organization_does_not_reach_the_project(self):
        bob = self.outsider()
        res = self.client.put(
            "/api/v1/approval-policies",
            params={"project": "p1"},
            json={"actions": [row(enabled=False)]},
            headers=self.h(bob),
        )

        self.assertEqual(res.status_code, 404, res.text)


class HardenedTest(HardeningCase):
    def setUp(self):
        super().setUp()
        self.organization(
            row(required=1, roles=["maintainer", "deployer"], expires_hours=12)
        )

    def test_every_hardening_is_saved(self):
        res = self.put(
            {
                "rules": {"email_approvers": True, "no_self_approval": True},
                "actions": [
                    row(required=3, roles=["maintainer"], expires_hours=6),
                    row("merge", roles=["developer"], member_ids=["dora"]),
                ],
            },
            "p1",
        )

        self.assertEqual(res.status_code, 200, res.text)
        rows = {a["action"]: a for a in res.json()["actions"]}
        self.assertEqual(
            (rows["release"]["required"], rows["release"]["expires_hours"]), (3, 6)
        )
        self.assertTrue(rows["merge"]["enabled"])
        self.assertEqual(res.json()["ineffective"], [])

    def test_a_member_holding_a_role_the_organization_names_may_be_named(self):
        res = self.put(
            {"actions": [row(roles=[], member_ids=["caio"], expires_hours=12)]}, "p1"
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.approvers(), ["caio"])

    def test_rules_the_organization_leaves_off_can_be_turned_on(self):
        self.organization(
            row(required=1, roles=["maintainer"]),
            email_approvers=False,
            no_self_approval=False,
        )

        res = self.put(
            {
                "rules": {"email_approvers": True, "no_self_approval": True},
                "actions": [],
            },
            "p1",
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json()["rules"], {"email_approvers": True, "no_self_approval": True}
        )

    def test_the_project_view_shows_the_organization_policy_it_hardens(self):
        self.put({"actions": [row("merge")]}, "p1")
        body = self.get("p1").json()
        floor = {a["action"]: a for a in body["organization"]["actions"]}

        self.assertTrue(floor["release"]["enabled"])
        self.assertFalse(floor["merge"]["enabled"])
        self.assertEqual(floor["release"]["roles"], ["maintainer", "deployer"])
        self.assertIsNone(self.get().json()["organization"])


class ExpiryTest(HardeningCase):
    def test_a_shorter_expiry_on_the_scopes_a_row_covers_is_saved(self):
        self.organization(row("deploy_test_low"))

        res = self.put({"actions": [row("deploy_test_low", expires_hours=36)]}, "p1")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["ineffective"], [])

    def test_saving_another_action_keeps_an_expiry_left_to_the_default(self):
        from app.modules.governance.repositories.approvals import PolicyStore

        self.organization(row("deploy_critical", expires_hours=48))
        self.stored(deploy_critical=row("deploy_critical"))

        res = self.put({"actions": [row("merge")]}, "p1")
        self.assertEqual(res.status_code, 200, res.text)

        with self.app.state.db.session() as s:
            store = PolicyStore(s)
            found = store.rows(store.policy_set(self.org["id"], "p1").id)

            self.assertIsNone(found["deploy_critical"].expires_hours)

        shown = {a["action"]: a for a in res.json()["actions"]}
        self.assertIsNone(shown["deploy_critical"]["expires_hours"])


class MergedTest(HardeningCase):
    """Overrides stored before the rule, or that the organization's policy outgrew since: what applies is never weaker than the organization's."""

    def setUp(self):
        super().setUp()
        self.organization(
            row(required=2, roles=["maintainer", "deployer"], expires_hours=12)
        )

    def test_an_action_turned_off_stays_on(self):
        self.stored(release=row(enabled=False))
        rule = self.effective().rule("release")

        self.assertTrue(rule.enabled)
        self.assertEqual(rule.required, 2)
        self.assertEqual(set(self.approvers()), {"bea", "caio"})
        self.assertIn("release.enabled", self.get("p1").json()["ineffective"])

    def test_the_higher_number_of_approvals_wins(self):
        self.stored(release=row(required=1, roles=["maintainer", "deployer"]))
        self.assertEqual(self.effective().rule("release").required, 2)

        self.stored(release=row(required=3, roles=["maintainer", "deployer"]))
        self.assertEqual(self.effective().rule("release").required, 3)

    def test_the_shorter_expiry_wins(self):
        from app.modules.governance.services.approvals.catalog import expires_hours

        self.stored(release=row(required=2, expires_hours=200))
        self.assertEqual(
            expires_hours("release", None, *self.effective().expiries("release")), 12
        )

        self.stored(release=row(required=2, expires_hours=3))
        self.assertEqual(
            expires_hours("release", None, *self.effective().expiries("release")), 3
        )

    def test_an_expiry_left_to_the_default_keeps_the_organization_one(self):
        from app.modules.governance.services.approvals.catalog import expires_hours

        self.organization(row("deploy_high_medium", expires_hours=30))
        self.stored(deploy_high_medium=row("deploy_high_medium"))
        limits = self.effective().expiries("deploy_high_medium")

        self.assertEqual(expires_hours("deploy_high_medium", "medium", *limits), 30)
        self.assertEqual(expires_hours("deploy_high_medium", "high", *limits), 24)

    def test_rules_the_organization_has_on_stay_on(self):
        self.stored({"email_approvers": False, "no_self_approval": False})
        policy = self.effective()

        self.assertTrue(policy.no_self_approval)
        self.assertTrue(policy.email_approvers)
        self.assertLessEqual(
            {"rules.no_self_approval", "rules.email_approvers"},
            set(self.get("p1").json()["ineffective"]),
        )

    def test_approvers_outside_the_organization_policy_add_nobody(self):
        self.stored(
            release=row(
                required=2, roles=["developer", "maintainer"], member_ids=["dora"]
            )
        )
        found = self.preview("p1")["p1"]["release"]

        self.assertEqual([a["user_id"] for a in found["approvers"]], ["bea"])
        self.assertIn("outside_organization", [w["code"] for w in found["warnings"]])

    def test_the_organization_turning_stricter_later_wins(self):
        self.put(
            {
                "actions": [
                    row(required=2, roles=["maintainer", "deployer"], expires_hours=12)
                ]
            },
            "p1",
        )
        self.organization(
            row(required=3, roles=["maintainer"], expires_hours=4),
            row("merge", roles=["maintainer"]),
            no_self_approval=True,
        )
        policy = self.effective()

        self.assertEqual(policy.rule("release").required, 3)
        self.assertEqual(min(h for h in policy.expiries("release") if h), 4)
        self.assertTrue(policy.rule("merge").enabled)
        self.assertEqual(self.approvers(), ["bea"])

    def test_approvers_both_policies_resolve_to_none_of_block_the_action(self):
        self.stored(release=row(required=1, roles=["maintainer"]))
        self.organization(row(required=1, roles=["deployer"], expires_hours=12))

        self.assertEqual(self.approvers(), [])


class NoOrganizationPolicyTest(HardeningCase):
    def test_without_an_organization_policy_the_override_applies(self):
        self.stored(release=row(roles=["developer"]))

        self.assertTrue(self.effective().rule("release").enabled)
        self.assertEqual(self.approvers(), ["dora"])

    def test_the_default_rules_still_bound_it(self):
        self.refused(
            {
                "rules": {"email_approvers": True, "no_self_approval": False},
                "actions": [],
            },
            "rules.no_self_approval",
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class GateTest(ApprovalCase):
    def test_an_override_stored_off_still_holds_the_deploy(self):
        from app.modules.governance.repositories.approvals import PolicyStore

        self.policy("deploy_high_medium")

        with self.app.state.db.session() as s:
            PolicyStore(s).save(
                self.org["id"],
                "p1",
                {"email_approvers": True, "no_self_approval": True},
                {
                    "deploy_high_medium": {
                        "enabled": False,
                        "required": 1,
                        "roles": ["maintainer"],
                        "member_ids": [],
                        "expires_hours": None,
                    }
                },
                None,
            )

        self.assertIn("approval", self.deploy().json())

    def test_a_requester_cannot_self_approve_through_an_override_that_allowed_it(self):
        from app.modules.governance.repositories.approvals import PolicyStore

        self.policy("deploy_high_medium", roles=["deployer"])

        with self.app.state.db.session() as s:
            PolicyStore(s).save(
                self.org["id"],
                "p1",
                {"email_approvers": True, "no_self_approval": False},
                {},
                None,
            )

        id = self.requested()
        self.work()

        self.assertEqual(self.decide(id).status_code, 403)
        self.assertEqual(self.decide(id, self.caio).status_code, 200)

import unittest
from types import SimpleNamespace

from app.services.access.caller import Caller

ORG = SimpleNamespace(id="o1", slug="acme")
OTHER = SimpleNamespace(id="o2", slug="beta")


def project(id: str, team_id: str | None, organization_id: str = "o1"):
    return SimpleNamespace(id=id, team_id=team_id, organization_id=organization_id)


def caller(
    role: str,
    memberships=(),
    scope=None,
    project_id=None,
    app_id=None,
) -> Caller:
    return Caller(
        user=SimpleNamespace(id="u1"),
        organizations=[(ORG, role)],
        organization=ORG,
        all_organizations=False,
        scope=scope,
        token_id=None,
        project_id=project_id,
        app_id=app_id,
        session_token=None,
        memberships=list(memberships),
    )


def granted(found):
    return sorted(p for p, ok in (found or {}).items() if ok)


EVERYTHING = [
    "app.configure",
    "app.flow",
    "app.release",
    "app.sync",
    "project.manage",
    "secrets.audit",
    "secrets.delete",
    "secrets.token",
    "secrets.view",
    "secrets.write",
]


class EffectivePermissionsTest(unittest.TestCase):
    def test_owners_and_admins_do_everything_on_every_project_with_or_without_a_team(
        self,
    ):
        for role in ("owner", "admin"):
            for found in (project("p1", "t1"), project("p2", None)):
                self.assertEqual(
                    granted(caller(role).project_permissions(found)), EVERYTHING
                )
                self.assertEqual(caller(role).project_role(found), role)

    def test_each_team_role(self):
        expected = {
            "maintainer": EVERYTHING,
            "deployer": [
                "app.configure",
                "app.flow",
                "app.release",
                "app.sync",
                "secrets.view",
                "secrets.write",
            ],
            "developer": [
                "app.configure",
                "app.flow",
                "app.sync",
                "secrets.view",
                "secrets.write",
            ],
            "viewer": [],
        }

        for role, permissions in expected.items():
            member = caller("member", [("o1", "t1", role)])
            found = member.project_permissions(project("p1", "t1"))
            self.assertIsNotNone(found, role)
            self.assertEqual(granted(found), permissions, role)

    def test_a_project_of_another_team_does_not_exist_for_a_member(self):
        member = caller("member", [("o1", "t1", "maintainer")])

        self.assertIsNone(member.project_permissions(project("p2", "t2")))
        self.assertFalse(member.reaches(project("p2", "t2")))

    def test_a_project_without_a_team_is_for_owners_and_admins_only(self):
        member = caller("member", [("o1", "t1", "maintainer")])

        self.assertFalse(member.reaches(project("p0", None)))
        self.assertTrue(caller("admin").reaches(project("p0", None)))

    def test_a_member_in_no_team_sees_nothing(self):
        self.assertFalse(caller("member").reaches(project("p1", "t1")))

    def test_two_teams_two_roles(self):
        member = caller("member", [("o1", "t1", "viewer"), ("o1", "t2", "deployer")])

        self.assertEqual(granted(member.project_permissions(project("p1", "t1"))), [])
        self.assertIn(
            "app.release", granted(member.project_permissions(project("p2", "t2")))
        )
        self.assertEqual(member.team_roles_in("o1"), {"t1": "viewer", "t2": "deployer"})

    def test_a_team_of_another_organization_gives_nothing_here(self):
        member = caller("member", [("o2", "t9", "maintainer")])

        self.assertFalse(member.reaches(project("p1", "t1")))
        self.assertFalse(member.reaches(project("p9", "t9", "o2")))

    def test_the_token_scope_narrows_the_team_role(self):
        member = caller("member", [("o1", "t1", "maintainer")], scope=["read", "write"])
        found = member.project_permissions(project("p1", "t1"))

        self.assertEqual(
            granted(found),
            ["app.configure", "app.flow", "app.sync", "secrets.view", "secrets.write"],
        )
        self.assertFalse(member.may(project("p1", "t1"), "app.release")[0])
        self.assertIn("scope", member.may(project("p1", "t1"), "app.release")[1])

    def test_the_token_reach_narrows_to_one_project_and_one_app(self):
        admin = caller("admin", project_id="p1", app_id="a1")

        self.assertTrue(admin.reaches(project("p1", "t1")))
        self.assertFalse(admin.reaches(project("p2", "t1")))
        self.assertTrue(admin.reaches(project("p1", "t1"), "a1"))
        self.assertFalse(admin.reaches(project("p1", "t1"), "a2"))

    def test_the_role_is_named_when_refused(self):
        member = caller("member", [("o1", "t1", "viewer")])
        ok, why = member.may(project("p1", "t1"), "app.sync")

        self.assertFalse(ok)
        self.assertIn("viewer", why)

    def test_organization_management_stays_with_the_organization_role(self):
        self.assertFalse(
            caller("member", [("o1", "t1", "maintainer")]).allows("o1", "org.manage")[0]
        )
        self.assertTrue(caller("admin").allows("o1", "org.manage")[0])

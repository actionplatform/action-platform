"""Members' e-mail addresses in `GET /members` and `GET /teams`: owners and admins see every one, a member their own, a maintainer those of their team's members."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

ANA = "ana@example.com"
BOB = "bob@example.com"
CAROL = "carol@example.com"
EVERYONE = {ANA, BOB, CAROL}
TEAM_ROLES = {"maintainer", "deployer", "developer", "viewer"}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class MemberEmailsTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Member, Team, TeamMember, User

        with self.app.state.db.session() as s:
            s.add(Team(id="t1", organization_id=self.org["id"], name="Web", slug="web"))
            s.add(Team(id="t2", organization_id=self.org["id"], name="Ops", slug="ops"))

            for user_id, name, email, team in (
                ("u-bob", "Bob", BOB, "t1"),
                ("u-carol", "Carol", CAROL, "t2"),
            ):
                s.add(User(id=user_id, name=name, email=email))
                s.add(
                    Member(
                        id=f"m-{user_id}",
                        organization_id=self.org["id"],
                        user_id=user_id,
                        role="member",
                    )
                )
                s.add(
                    TeamMember(
                        id=f"tm-{user_id}", team_id=team, user_id=user_id, role="viewer"
                    )
                )

    def seat(self, role: str) -> None:
        from app.core.db.models import Member, TeamMember

        with self.app.state.db.session() as s:
            s.query(TeamMember).filter_by(user_id=self.user_id).delete()
            ana = s.query(Member).filter_by(user_id=self.user_id).one()

            if role in ("owner", "admin"):
                ana.role = role

                return

            ana.role = "member"

            if role != "teamless":
                s.add(
                    TeamMember(
                        id="tm-ana", team_id="t1", user_id=self.user_id, role=role
                    )
                )

    def members(self) -> dict[str, str | None]:
        res = self.client.get("/api/v1/members", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return {m["name"]: m["email"] for m in res.json()}

    def team_members(self) -> dict[str, str | None]:
        res = self.client.get("/api/v1/teams", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return {m["name"]: m["email"] for t in res.json() for m in t["members"]}

    def seen(self, rows: dict[str, str | None]) -> set[str]:
        return {email for email in rows.values() if email}

    def test_each_role_sees_the_emails_it_may(self):
        expected = {
            "owner": EVERYONE,
            "admin": EVERYONE,
            "maintainer": {ANA, BOB},
            "deployer": {ANA},
            "developer": {ANA},
            "viewer": {ANA},
            "teamless": {ANA},
        }

        for role, emails in expected.items():
            with self.subTest(role=role):
                self.seat(role)
                rostered = {BOB, CAROL} | ({ANA} if role in TEAM_ROLES else set())

                rows = self.members()
                self.assertEqual(set(rows), {"Ana", "Bob", "Carol"})
                self.assertEqual(self.seen(rows), emails)
                self.assertEqual(self.seen(self.team_members()), emails & rostered)

    def test_names_and_roles_stay_visible_to_a_viewer(self):
        self.seat("viewer")
        res = self.client.get("/api/v1/members", headers=self.h()).json()
        bob = next(m for m in res if m["name"] == "Bob")

        self.assertIsNone(bob["email"])
        self.assertEqual(bob["role"], "member")
        self.assertEqual([t["name"] for t in bob["teams"]], ["Web"])

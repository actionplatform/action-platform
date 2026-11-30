"""A member leaves an organization on their own: every role but the last owner, with a session or a token that may write."""

from __future__ import annotations

from tests.roles import ROLES, RoleCase

LEAVE = "/api/v1/organization/leave"


class LeaveOrganizationTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()

    def leave(self, token: str | None = None, organization: str | None = None):
        headers = self.h(token)

        if organization:
            headers["X-Organization"] = organization

        return self.client.post(LEAVE, headers=headers)

    def second_owner(self) -> None:
        res = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": self.org["id"],
                "name": "Olga",
                "email": "olga@example.com",
                "password": "password1",
                "role": "owner",
            },
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

    def seats_of_ana(self) -> tuple[str | None, int]:
        from app.core.db.models import Member, Team, TeamMember

        with self.app.state.db.session() as s:
            role = (
                s.query(Member.role)
                .filter_by(user_id=self.user_id, organization_id=self.org["id"])
                .scalar()
            )
            teams = (
                s.query(TeamMember)
                .join(Team, Team.id == TeamMember.team_id)
                .filter(
                    TeamMember.user_id == self.user_id,
                    Team.organization_id == self.org["id"],
                )
                .count()
            )

        return role, teams

    def rejoin(self) -> None:
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            if (
                s.query(Member)
                .filter_by(user_id=self.user_id, organization_id=self.org["id"])
                .first()
                is None
            ):
                s.add(
                    Member(
                        id="m-ana",
                        organization_id=self.org["id"],
                        user_id=self.user_id,
                        role="member",
                    )
                )

    def test_every_role_leaves_and_its_team_seats_go_with_it(self):
        self.second_owner()

        for role in ROLES:
            with self.subTest(role=role):
                self.rejoin()
                self.as_role(role)

                res = self.leave()

                self.assertEqual(res.status_code, 204, res.text)
                self.assertEqual(self.seats_of_ana(), (None, 0))

    def test_the_last_owner_cannot_leave(self):
        res = self.leave()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("at least one owner", res.json()["detail"])
        self.assertEqual(self.seats_of_ana()[0], "owner")

    def test_an_owner_leaves_when_another_owner_stays(self):
        self.second_owner()

        self.assertEqual(self.leave().status_code, 204)

    def test_a_read_token_or_one_limited_to_a_project_cannot_leave(self):
        self.as_role("developer")

        for scope in ("read", "read write project:p1"):
            with self.subTest(scope=scope):
                self.assertEqual(self.leave(self.token(scope)).status_code, 403)
                self.assertEqual(self.seats_of_ana()[0], "member")

    def test_a_token_that_may_write_leaves(self):
        self.as_role("developer")

        self.assertEqual(self.leave(self.token("read write")).status_code, 204)
        self.assertEqual(self.seats_of_ana(), (None, 0))

    def test_the_tokens_stop_reaching_the_organization_at_once(self):
        self.as_role("developer")
        scoped = self.token(f"read write org:{self.org['id']}")
        self.assertEqual(
            self.client.get("/api/v1/me", headers=self.h(scoped)).status_code, 200
        )

        self.assertEqual(self.leave().status_code, 204)

        self.assertEqual(
            self.client.get("/api/v1/me", headers=self.h(scoped)).status_code, 401
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps", headers=self.h(scoped)
            ).status_code,
            401,
        )

    def test_a_session_moves_to_another_organization_after_leaving(self):
        beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        self.second_owner()

        self.assertEqual(self.leave(organization=self.org["id"]).status_code, 204)

        me = self.client.get("/api/v1/me", headers=self.h()).json()
        self.assertEqual(me["organization"]["id"], beta["id"])
        session = self.client.get(
            "/api/auth/session", headers={"X-Session-Token": self.session}
        ).json()
        self.assertEqual([o["id"] for o in session["organizations"]], [beta["id"]])

    def test_an_organization_the_caller_is_not_in_is_not_found(self):
        bob = self.outsider()

        res = self.leave(bob, organization=self.org["id"])

        self.assertEqual(res.status_code, 404, res.text)
        self.assertEqual(
            self.client.get("/api/v1/me", headers=self.h(bob)).json()["role"], "owner"
        )

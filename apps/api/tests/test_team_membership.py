from __future__ import annotations

from tests.test_access import GateCase


class InvitationFlowTest(GateCase):
    def setUp(self):
        super().setUp()
        self.core = self.client.post(
            "/api/v1/teams", json={"name": "Core"}, headers=self.h()
        ).json()["id"]

    def invite(self, **body):
        return self.client.post(
            "/api/v1/invitations",
            json={"email": "bob@example.com", **body},
            headers=self.h(),
        )

    def join(self, invitation_id: str) -> dict:
        bob = self.client.post(
            "/api/auth/sign-up",
            json={
                "name": "Bob",
                "email": "bob@example.com",
                "password": "password1",
                "invitation_id": invitation_id,
            },
        ).json()
        accepted = self.client.post(
            f"/api/auth/invitations/{invitation_id}/accept",
            headers={"X-Session-Token": bob["session"]["token"]},
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)

        return bob

    def test_a_member_needs_a_team_and_a_role(self):
        refused = self.invite(role="member")

        self.assertEqual(refused.status_code, 400, refused.text)
        self.assertIn("team", refused.json()["detail"])
        self.assertEqual(
            self.invite(
                role="member", teams=[{"team_id": "nope", "role": "viewer"}]
            ).status_code,
            404,
        )
        self.assertEqual(
            self.invite(
                role="member", teams=[{"team_id": self.core, "role": "king"}]
            ).status_code,
            400,
        )
        self.assertEqual(self.invite(role="king").status_code, 400)

    def test_a_member_joins_their_team_with_the_role_picked(self):
        invited = self.invite(
            role="member", teams=[{"team_id": self.core, "role": "deployer"}]
        )
        self.assertEqual(invited.status_code, 201, invited.text)
        self.assertEqual(
            [(t["name"], t["role"]) for t in invited.json()["team_roles"]],
            [("Core", "deployer")],
        )

        bob = self.join(invited.json()["id"])

        members = {
            m["email"]: (m["role"], [(t["name"], t["role"]) for t in m["teams"]])
            for m in self.client.get("/api/v1/members", headers=self.h()).json()
        }
        self.assertEqual(members["bob@example.com"], ("member", [("Core", "deployer")]))
        me = self.client.get(
            "/api/v1/me", headers=self.h(bob["session"]["token"])
        ).json()
        self.assertEqual(me["role"], "member")
        self.assertEqual(
            [(t["name"], t["role"]) for t in me["teams"]], [("Core", "deployer")]
        )

    def test_an_admin_joins_without_a_team(self):
        invited = self.invite(role="admin")

        self.assertEqual(invited.status_code, 201, invited.text)
        self.join(invited.json()["id"])
        members = {
            m["email"]: m["role"]
            for m in self.client.get("/api/v1/members", headers=self.h()).json()
        }
        self.assertEqual(members["bob@example.com"], "admin")

    def test_an_older_client_sending_a_team_role_lands_in_general(self):
        invited = self.invite(role="viewer")

        self.assertEqual(invited.status_code, 201, invited.text)
        self.assertEqual(
            [(t["name"], t["role"]) for t in invited.json()["team_roles"]],
            [("General", "viewer")],
        )


class TeamRolesTest(GateCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.bob = self.member("bob@example.com")

    def member(self, email: str) -> str:
        from app.core.db.models import Member, User

        with self.app.state.db.session() as s:
            user = User(id=email, name=email, email=email)
            s.add(user)
            s.flush()
            s.add(
                Member(
                    id=email,
                    organization_id=self.org["id"],
                    user_id=email,
                    role="member",
                )
            )

        return email

    def test_set_and_show_a_members_team_role(self):
        team = self.team_role("maintainer")
        self.client.get("/api/v1/me", headers=self.h())
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).filter(Member.user_id == self.user_id).update(
                {"role": "owner"}
            )

        added = self.client.post(
            f"/api/v1/teams/{team}/members",
            json={"user_id": self.bob, "role": "viewer"},
            headers=self.h(),
        )
        self.assertEqual(added.status_code, 201, added.text)
        changed = self.client.put(
            f"/api/v1/teams/{team}/members/{self.bob}",
            json={"role": "deployer"},
            headers=self.h(),
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        rows = self.client.get("/api/v1/teams", headers=self.h()).json()
        self.assertEqual(
            {m["email"]: m["role"] for m in rows[0]["members"]}[self.bob], "deployer"
        )
        self.assertEqual(rows[0]["projects"], [{"id": "p1", "name": "Web"}])
        self.assertEqual(
            self.client.put(
                f"/api/v1/teams/{team}/members/{self.bob}",
                json={"role": "king"},
                headers=self.h(),
            ).status_code,
            400,
        )

    def test_a_maintainer_manages_their_own_team_only(self):
        mine = self.team_role("maintainer")
        other = self.client.post(
            "/api/v1/teams", json={"name": "Other"}, headers=self.h()
        )
        self.assertEqual(other.status_code, 403)
        from app.core.db.models import Team

        with self.app.state.db.session() as s:
            s.add(
                Team(
                    id="other",
                    organization_id=self.org["id"],
                    name="Other",
                    slug="other",
                )
            )

        self.assertEqual(
            self.client.post(
                f"/api/v1/teams/{mine}/members",
                json={"user_id": self.bob, "role": "developer"},
                headers=self.h(),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.put(
                f"/api/v1/teams/{mine}/members/{self.bob}",
                json={"role": "viewer"},
                headers=self.h(),
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/teams/{mine}/members/{self.bob}", headers=self.h()
            ).status_code,
            204,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/teams/other/members",
                json={"user_id": self.bob, "role": "developer"},
                headers=self.h(),
            ).status_code,
            403,
        )

    def test_a_developer_cannot_change_the_team(self):
        team = self.team_role("developer")

        self.assertEqual(
            self.client.post(
                f"/api/v1/teams/{team}/members",
                json={"user_id": self.bob, "role": "viewer"},
                headers=self.h(),
            ).status_code,
            403,
        )

    def test_the_organization_role_is_owner_admin_or_member(self):
        refused = self.client.patch(
            f"/api/v1/members/{self.bob}", json={"role": "developer"}, headers=self.h()
        )

        self.assertEqual(refused.status_code, 400, refused.text)
        self.assertIn("team", refused.json()["detail"])
        self.assertEqual(
            self.client.patch(
                f"/api/v1/members/{self.bob}", json={"role": "admin"}, headers=self.h()
            ).status_code,
            200,
        )

    def test_a_team_lists_only_the_projects_the_caller_sees(self):
        from app.core.db.models import Member, Team, TeamMember

        with self.app.state.db.session() as s:
            s.add(Team(id="x", organization_id=self.org["id"], name="X", slug="x"))
            s.add(Team(id="y", organization_id=self.org["id"], name="Y", slug="y"))
            s.flush()
            s.add(TeamMember(id="ty", team_id="y", user_id=self.user_id, role="viewer"))
            s.query(Member).filter(Member.user_id == self.user_id).update(
                {"role": "member"}
            )
            from app.core.db.models import Project

            s.get(Project, "p1").team_id = "x"

        rows = {
            t["id"]: t
            for t in self.client.get("/api/v1/teams", headers=self.h()).json()
        }
        self.assertEqual(rows["x"]["projects"], [])

"""A `GateCase` that signs Ana in as each organization or team role in turn, on project `p1`."""

from __future__ import annotations

from tests.test_access import GateCase

ROLES = (
    "owner",
    "admin",
    "maintainer",
    "deployer",
    "developer",
    "viewer",
    "teamless",
)
RELEASERS = ("owner", "admin", "maintainer", "deployer")
MANAGERS = ("owner", "admin", "maintainer")


class RoleCase(GateCase):
    def as_role(self, role: str) -> None:
        """Ana as `role`: owner or admin of the organization, a member holding a team role in the team owning `p1`, or (`teamless`) a member of no team."""
        from sqlalchemy import delete, update

        from app.core.db.models import Member, Project, Team, TeamMember

        with self.app.state.db.session() as s:
            s.execute(delete(TeamMember).where(TeamMember.user_id == self.user_id))
            s.execute(
                update(Member)
                .where(Member.user_id == self.user_id)
                .values(role=role if role in ("owner", "admin") else "member")
            )

            if role in ("owner", "admin", "teamless"):
                return

            if s.get(Team, "t-roles") is None:
                s.add(
                    Team(
                        id="t-roles",
                        organization_id=self.org["id"],
                        name="Roles",
                        slug="roles",
                    )
                )
                s.flush()

            s.add(
                TeamMember(
                    id="tm-roles", team_id="t-roles", user_id=self.user_id, role=role
                )
            )
            project = s.get(Project, "p1")

            if project is not None:
                project.team_id = "t-roles"

    @staticmethod
    def expected(role: str, allowed: tuple[str, ...], ok: int = 200) -> int:
        """The status `role` gets: 404 without a team (the project does not exist for them), `ok` when in `allowed`, else 403."""
        if role == "teamless":
            return 404

        return ok if role in allowed else 403

    def outsider(self) -> str:
        """The session of Bob, owner of organization Beta and of no other: a user from another organization."""
        from sqlalchemy import update

        from app.core.db.models import User

        beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        added = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": beta["id"],
                "name": "Bob",
                "email": "bob@example.com",
                "password": "password1",
                "role": "owner",
            },
            headers=self.h(),
        )
        assert added.status_code == 201, added.text

        with self.app.state.db.session() as s:
            s.execute(
                update(User)
                .where(User.email == "bob@example.com")
                .values(must_change_password=False)
            )

        signed = self.client.post(
            "/api/auth/sign-in",
            json={"email": "bob@example.com", "password": "password1"},
        )
        assert signed.status_code == 200, signed.text

        return signed.json()["session"]["token"]

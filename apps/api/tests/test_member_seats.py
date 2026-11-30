"""Who may seat an owner, and which invitations can still be canceled."""

from __future__ import annotations

from tests.roles import ROLES, RoleCase


class AddMemberTest(RoleCase):
    def add(self, email: str, role: str, organization_id: str | None = None):
        return self.client.post(
            "/api/auth/members",
            json={
                "organization_id": organization_id or self.org["id"],
                "name": email.split("@")[0],
                "email": email,
                "password": "password1",
                "role": role,
            },
            headers=self.h(),
        )

    def role_of(self, email: str) -> str | None:
        from app.core.db.models import Member, User

        with self.app.state.db.session() as s:
            return (
                s.query(Member.role)
                .join(User, User.id == Member.user_id)
                .filter(User.email == email, Member.organization_id == self.org["id"])
                .scalar()
            )

    def test_only_an_owner_seats_an_owner(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                email = f"owner-by-{role}@example.com"

                self.assertEqual(
                    self.add(email, "owner").status_code,
                    201 if role == "owner" else 403,
                )
                self.assertEqual(
                    self.role_of(email), "owner" if role == "owner" else None
                )

    def test_an_admin_cannot_seat_an_existing_account_as_owner(self):
        beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        self.assertEqual(
            self.add("bob@example.com", "member", beta["id"]).status_code, 201
        )
        self.as_role("admin")

        self.assertEqual(self.add("bob@example.com", "owner").status_code, 403)
        self.assertIsNone(self.role_of("bob@example.com"))

    def test_an_admin_still_seats_admins_members_and_team_roles(self):
        self.as_role("admin")

        for role in ("admin", "member", "developer"):
            with self.subTest(role=role):
                self.assertEqual(self.add(f"{role}@example.com", role).status_code, 201)


class CancelInvitationTest(RoleCase):
    def invite(self, email: str) -> str:
        res = self.client.post(
            "/api/v1/invitations",
            json={"email": email, "role": "admin"},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

        return res.json()["id"]

    def status_of(self, id: str) -> str:
        from app.core.db.models import Invitation

        with self.app.state.db.session() as s:
            return s.get(Invitation, id).status

    def cancel(self, id: str):
        return self.client.delete(f"/api/v1/invitations/{id}", headers=self.h())

    def test_a_pending_invitation_is_canceled(self):
        id = self.invite("carol@example.com")

        self.assertEqual(self.cancel(id).status_code, 204)
        self.assertEqual(self.status_of(id), "canceled")

    def test_an_accepted_invitation_stays_accepted(self):
        from app.core.db.models import Invitation

        id = self.invite("dave@example.com")

        with self.app.state.db.session() as s:
            s.get(Invitation, id).status = "accepted"

        self.assertEqual(self.cancel(id).status_code, 409)
        self.assertEqual(self.status_of(id), "accepted")

    def test_only_owners_and_admins_cancel(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role("owner")
                id = self.invite(f"inv-{role}@example.com")
                self.as_role(role)

                self.assertEqual(
                    self.cancel(id).status_code,
                    204 if role in ("owner", "admin") else 403,
                )

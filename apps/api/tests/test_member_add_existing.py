"""Adding a member by e-mail: a new account is seated at once, an account that already exists is only invited."""

from __future__ import annotations

from tests.roles import ROLES, RoleCase
from tests.test_invitation_email import Outbox


class AddExistingAccountTest(RoleCase):
    def setUp(self):
        from app.core.db.models import Session

        super().setUp()
        self.beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        self.add("bob@example.com", "owner", self.beta["id"], password="password1")
        self.bob = self.sign_in("bob@example.com")

        with self.app.state.db.session() as s:
            s.query(Session).filter_by(token=self.session).update(
                {"active_organization_id": self.org["id"]}
            )

    def add(
        self,
        email: str,
        role: str,
        organization_id: str | None = None,
        password: str = "",
        session: str | None = None,
    ):
        return self.client.post(
            "/api/auth/members",
            json={
                "organization_id": organization_id or self.org["id"],
                "name": email.split("@")[0] if password else "",
                "email": email,
                "password": password,
                "role": role,
            },
            headers=self.h(session),
        )

    def sign_in(self, email: str) -> str:
        from app.core.db.models import User

        with self.app.state.db.session() as s:
            s.query(User).filter_by(email=email).update({"must_change_password": False})

        res = self.client.post(
            "/api/auth/sign-in", json={"email": email, "password": "password1"}
        )
        assert res.status_code == 200, res.text

        return res.json()["session"]["token"]

    def role_of(self, email: str) -> str | None:
        from app.core.db.models import Member, User

        with self.app.state.db.session() as s:
            return (
                s.query(Member.role)
                .join(User, User.id == Member.user_id)
                .filter(User.email == email, Member.organization_id == self.org["id"])
                .scalar()
            )

    def pending(self) -> list[tuple[str, str]]:
        from app.core.db.models import Invitation

        with self.app.state.db.session() as s:
            return [
                (i.email, i.role)
                for i in s.query(Invitation).filter_by(
                    organization_id=self.org["id"], status="pending"
                )
            ]

    def test_an_existing_account_is_invited_not_seated(self):
        res = self.add("bob@example.com", "admin")

        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertTrue(body["existed"])
        self.assertEqual(body["invitation"]["email"], "bob@example.com")
        self.assertEqual(body["invitation"]["role"], "admin")
        self.assertEqual(body["invitation"]["status"], "pending")
        self.assertIsNone(self.role_of("bob@example.com"))
        self.assertEqual(self.pending(), [("bob@example.com", "admin")])

    def test_the_person_joins_by_accepting(self):
        id = self.add("bob@example.com", "admin").json()["invitation"]["id"]

        accepted = self.client.post(
            f"/api/auth/invitations/{id}/accept", headers=self.h(self.bob)
        )

        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(self.role_of("bob@example.com"), "admin")

    def test_a_member_or_a_team_role_is_invited_into_general(self):
        for role, seat in (("member", "developer"), ("viewer", "viewer")):
            with self.subTest(role=role):
                from app.core.db.models import Invitation

                with self.app.state.db.session() as s:
                    s.query(Invitation).delete()

                body = self.add("bob@example.com", role).json()

                self.assertEqual(body["invitation"]["role"], "member")
                self.assertEqual(
                    [(t["name"], t["role"]) for t in body["invitation"]["team_roles"]],
                    [("General", seat)],
                )
                self.assertIsNone(self.role_of("bob@example.com"))

    def test_the_invitation_is_emailed_when_smtp_is_set_up(self):
        outbox = Outbox()
        self.app.state.mailer = outbox

        body = self.add("bob@example.com", "admin").json()

        self.assertEqual(body["invitation"]["email_state"], "sent")
        self.assertEqual([m.to for m in outbox.sent], ["bob@example.com"])

    def test_without_smtp_the_invitation_waits_for_its_link(self):
        body = self.add("bob@example.com", "admin").json()

        self.assertEqual(body["invitation"]["email_state"], "off")

    def test_a_new_account_is_still_seated_at_once(self):
        res = self.add("carol@example.com", "admin", password="password1")

        self.assertEqual(res.status_code, 201, res.text)
        self.assertFalse(res.json()["existed"])
        self.assertIsNone(res.json()["invitation"])
        self.assertEqual(self.role_of("carol@example.com"), "admin")

    def test_only_owners_and_admins_invite_an_existing_account(self):
        for role in ROLES:
            with self.subTest(role=role):
                from app.core.db.models import Invitation

                with self.app.state.db.session() as s:
                    s.query(Invitation).delete()

                self.as_role(role)

                self.assertEqual(
                    self.add("bob@example.com", "admin").status_code,
                    201 if role in ("owner", "admin") else 403,
                )
                self.assertIsNone(self.role_of("bob@example.com"))

    def test_only_an_owner_invites_an_existing_account_as_owner(self):
        self.as_role("admin")

        self.assertEqual(self.add("bob@example.com", "owner").status_code, 403)
        self.assertEqual(self.pending(), [])

    def test_a_member_already_in_stays_a_conflict(self):
        self.assertEqual(self.add("ana@example.com", "admin").status_code, 409)

    def test_a_user_of_another_organization_cannot_add_to_this_one(self):
        self.assertEqual(
            self.add("carol@example.com", "admin", session=self.bob).status_code, 403
        )
        self.assertIsNone(self.role_of("carol@example.com"))

    def test_an_api_token_does_not_reach_the_route(self):
        token = self.token("read write release admin")

        self.assertEqual(
            self.add("bob@example.com", "admin", session=token).status_code, 401
        )

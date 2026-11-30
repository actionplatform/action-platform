"""An invitation holds only while whoever sent it may still issue it: accepting checks the inviter's power now."""

from __future__ import annotations

from tests.roles import ROLES, RoleCase


class InviterPowerTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import Session

        self.carol = self.account("carol@example.com")

        with self.app.state.db.session() as s:
            s.query(Session).filter_by(token=self.session).update(
                {"active_organization_id": self.org["id"]}
            )

    def account(self, email: str) -> str:
        """The session of a new account that belongs to another organization (Beta), not to Acme."""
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
                "name": email.split("@")[0],
                "email": email,
                "password": "password1",
                "role": "owner",
            },
            headers=self.h(),
        )
        assert added.status_code == 201, added.text

        with self.app.state.db.session() as s:
            s.execute(
                update(User)
                .where(User.email == email)
                .values(must_change_password=False)
            )

        signed = self.client.post(
            "/api/auth/sign-in", json={"email": email, "password": "password1"}
        )
        assert signed.status_code == 200, signed.text

        return signed.json()["session"]["token"]

    def invite(self, role: str) -> str:
        self.as_role("owner")
        res = self.client.post(
            "/api/v1/invitations",
            json={"email": "carol@example.com", "role": role},
            headers={**self.h(), "X-Organization": self.org["id"]},
        )
        assert res.status_code == 201, res.text

        return res.json()["id"]

    def accept(self, id: str):
        return self.client.post(
            f"/api/auth/invitations/{id}/accept", headers=self.h(self.carol)
        )

    def role_of_carol(self) -> str | None:
        from app.core.db.models import Member, User

        with self.app.state.db.session() as s:
            return (
                s.query(Member.role)
                .join(User, User.id == Member.user_id)
                .filter(
                    User.email == "carol@example.com",
                    Member.organization_id == self.org["id"],
                )
                .scalar()
            )

    def reset(self) -> None:
        from app.core.db.models import Invitation, Member, User

        with self.app.state.db.session() as s:
            carol = s.query(User).filter_by(email="carol@example.com").one()
            s.query(Member).filter_by(
                user_id=carol.id, organization_id=self.org["id"]
            ).delete()
            s.query(Invitation).delete()

    def test_an_admin_invitation_holds_while_the_inviter_may_manage_the_organization(
        self,
    ):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                id = self.invite("admin")
                self.as_role(role)

                res = self.accept(id)
                holds = role in ("owner", "admin")

                self.assertEqual(res.status_code, 200 if holds else 400, res.text)
                self.assertEqual(self.role_of_carol(), "admin" if holds else None)

                if not holds:
                    self.assertIn("no longer", res.json()["detail"])

    def test_an_owner_invitation_holds_only_while_the_inviter_is_an_owner(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                id = self.invite("owner")
                self.as_role(role)

                res = self.accept(id)

                self.assertEqual(res.status_code, 200 if role == "owner" else 400)
                self.assertEqual(
                    self.role_of_carol(), "owner" if role == "owner" else None
                )

    def test_an_invitation_dies_when_its_inviter_leaves_the_organization(self):
        from app.core.db.models import Member

        id = self.invite("admin")

        with self.app.state.db.session() as s:
            s.query(Member).filter_by(
                user_id=self.user_id, organization_id=self.org["id"]
            ).delete()

        res = self.accept(id)

        self.assertEqual(res.status_code, 400)
        self.assertIn("no longer a member", res.json()["detail"])
        self.assertIsNone(self.role_of_carol())

    def test_the_check_is_made_when_accepting_whatever_changed_the_role(self):
        id = self.invite("admin")
        self.as_role("developer")
        self.assertEqual(self.accept(id).status_code, 400)

        self.as_role("admin")

        self.assertEqual(self.accept(id).status_code, 200)
        self.assertEqual(self.role_of_carol(), "admin")

    def test_an_invitation_sent_with_an_admin_token_holds_like_one_from_the_session(
        self,
    ):
        token = self.token("read write release admin")
        res = self.client.post(
            "/api/v1/invitations",
            json={"email": "carol@example.com", "role": "admin"},
            headers=self.h(token),
        )
        self.assertEqual(res.status_code, 201, res.text)

        self.assertEqual(self.accept(res.json()["id"]).status_code, 200)

    def invite_new(self, email: str) -> str:
        self.as_role("owner")
        res = self.client.post(
            "/api/v1/invitations",
            json={"email": email, "role": "admin"},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

        return res.json()["id"]

    def sign_up(self, email: str, invitation_id: str):
        return self.client.post(
            "/api/auth/sign-up",
            json={
                "name": "Dave",
                "email": email,
                "password": "password1",
                "invitation_id": invitation_id,
            },
        )

    def test_a_dead_invitation_opens_no_sign_up(self):
        id = self.invite_new("dave@example.com")
        self.as_role("developer")

        res = self.sign_up("dave@example.com", id)

        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("no longer valid", res.json()["detail"])

    def test_a_live_invitation_still_opens_the_sign_up(self):
        id = self.invite_new("erin@example.com")

        self.assertEqual(self.sign_up("erin@example.com", id).status_code, 201)

    def dan(self) -> str:
        """The session of Dan, a second admin of Acme."""
        from app.core.db.models import User

        added = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": self.org["id"],
                "name": "Dan",
                "email": "dan@example.com",
                "password": "password1",
                "role": "admin",
            },
            headers=self.h(),
        )
        assert added.status_code == 201, added.text

        with self.app.state.db.session() as s:
            s.query(User).filter_by(email="dan@example.com").update(
                {"must_change_password": False}
            )

        return self.client.post(
            "/api/auth/sign-in",
            json={"email": "dan@example.com", "password": "password1"},
        ).json()["session"]["token"]

    def test_inviting_again_reissues_a_dead_invitation_under_the_new_inviter(self):
        dan = self.dan()
        id = self.invite("admin")
        self.as_role("developer")
        self.assertEqual(self.accept(id).status_code, 400)

        again = self.client.post(
            "/api/v1/invitations",
            json={"email": "carol@example.com", "role": "admin"},
            headers=self.h(dan),
        )

        self.assertEqual(again.status_code, 201, again.text)
        self.assertEqual((again.json()["id"], again.json()["inviter"]), (id, "Dan"))
        self.assertEqual(self.accept(id).status_code, 200)

    def test_resending_reissues_the_invitation_under_whoever_resends_it(self):
        from tests.test_invitation_email import Outbox

        dan = self.dan()
        self.app.state.mailer = Outbox()
        id = self.invite("admin")
        self.as_role("developer")

        resent = self.client.post(
            f"/api/v1/invitations/{id}/resend", headers=self.h(dan)
        )

        self.assertEqual(resent.status_code, 200, resent.text)
        self.assertEqual(resent.json()["inviter"], "Dan")
        self.assertEqual(self.accept(id).status_code, 200)

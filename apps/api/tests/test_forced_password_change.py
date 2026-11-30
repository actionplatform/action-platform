from __future__ import annotations

from tests.test_operators import OperatorCase

REQUIRED = "password_change_required"


class ForcedPasswordChangeCase(OperatorCase):
    def add_member(self, owner, email="bob@example.com", password="chosen-by-ana"):
        res = self.client.post(
            "/api/auth/members",
            json={
                "organization_id": owner["org"]["id"],
                "name": "Bob",
                "email": email,
                "password": password,
                "role": "developer",
            },
            headers=self.h(owner["token"]),
        )
        self.assertEqual(res.status_code, 201, res.text)

    def bob(self, password="chosen-by-ana") -> dict:
        signed = self.sign_in("bob@example.com", password)
        self.assertEqual(signed.status_code, 200, signed.text)

        return signed.json()

    def change(self, token, current="chosen-by-ana", new="bobs-own-password"):
        return self.client.post(
            "/api/auth/password/change",
            json={"current_password": current, "new_password": new},
            headers=self.h(token),
        )

    def refused(self, res):
        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(res.json()["detail"]["code"], REQUIRED)


class MarkedAccountsTest(ForcedPasswordChangeCase):
    def test_a_member_added_with_a_password_is_marked(self):
        self.add_member(self.owner())

        self.assertTrue(self.bob()["user"]["must_change_password"])

    def test_an_operator_created_account_with_a_password_is_marked(self):
        self.owner()
        self.run_cli(
            "users",
            "create",
            "bob@example.com",
            "--name",
            "Bob",
            "--password-stdin",
            input="chosen-by-ana\n",
        )

        self.assertTrue(self.bob()["user"]["must_change_password"])

    def test_an_operator_created_account_with_a_link_is_not_marked(self):
        self.owner()
        out = self.run_cli("users", "create", "bob@example.com", "--name", "Bob").output
        self.client.post(
            "/api/auth/password/reset",
            json={"token": self.link_token(out), "password": "chosen-by-bob"},
        )

        self.assertFalse(self.bob("chosen-by-bob")["user"]["must_change_password"])

    def test_self_sign_up_is_not_marked(self):
        signed = self.sign_up().json()

        self.assertFalse(signed["user"]["must_change_password"])

    def test_a_password_reset_settles_the_mark(self):
        self.add_member(self.owner())
        out = self.run_cli("users", "reset-password", "bob@example.com").output
        self.client.post(
            "/api/auth/password/reset",
            json={"token": self.link_token(out), "password": "chosen-by-bob"},
        )

        self.assertFalse(self.bob("chosen-by-bob")["user"]["must_change_password"])


class PendingSessionTest(ForcedPasswordChangeCase):
    def setUp(self):
        super().setUp()
        self.add_member(self.owner())
        self.token = self.bob()["session"]["token"]

    def test_reads_its_own_session(self):
        who = self.client.get("/api/auth/session", headers=self.h(self.token))

        self.assertEqual(who.status_code, 200, who.text)
        self.assertTrue(who.json()["user"]["must_change_password"])

    def test_auth_routes_are_refused(self):
        self.refused(self.client.get("/api/auth/sessions", headers=self.h(self.token)))
        self.refused(
            self.client.post(
                "/api/auth/tokens",
                json={"name": "cli", "scope": "read"},
                headers=self.h(self.token),
            )
        )

    def test_api_routes_are_refused(self):
        self.refused(self.me(self.token))

    def test_signs_out(self):
        res = self.client.post("/api/auth/sign-out", headers=self.h(self.token))

        self.assertEqual(res.status_code, 204)

    def test_changing_the_password_opens_everything(self):
        self.assertEqual(self.change(self.token).status_code, 204)

        who = self.client.get("/api/auth/session", headers=self.h(self.token)).json()
        self.assertFalse(who["user"]["must_change_password"])
        self.assertEqual(self.me(self.token).status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/auth/sessions", headers=self.h(self.token)
            ).status_code,
            200,
        )

    def test_a_wrong_current_password_keeps_the_mark(self):
        self.assertEqual(self.change(self.token, current="nope").status_code, 400)

        self.refused(self.me(self.token))

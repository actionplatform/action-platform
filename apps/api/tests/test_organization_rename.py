from __future__ import annotations

from tests.test_access import GateCase


class OrganizationRenameTest(GateCase):
    def patch(self, body, headers=None):
        return self.client.patch(
            "/api/v1/organization", json=body, headers=headers or self.h()
        )

    def test_an_owner_renames_the_organization(self):
        res = self.patch({"name": "  Acme Inc  "})

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(), {"id": self.org["id"], "name": "Acme Inc", "slug": "acme"}
        )
        listed = self.client.get("/api/v1/organizations", headers=self.h()).json()
        self.assertEqual(listed[0]["name"], "Acme Inc")

    def test_the_name_is_trimmed_and_bounded(self):
        for name in ("", "   ", "x" * 101):
            self.assertEqual(self.patch({"name": name}).status_code, 422, name)

        self.assertEqual(self.patch({"name": "x" * 100}).status_code, 200)
        self.assertEqual(self.patch({}).status_code, 422)

    def test_a_member_without_org_manage_cannot_rename(self):
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            member = s.query(Member).filter_by(user_id=self.user_id).one()
            member.role = "developer"

        res = self.patch({"name": "Nope"})

        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(
            self.client.get("/api/v1/organizations", headers=self.h()).json()[0][
                "name"
            ],
            "Acme",
        )

    def test_a_token_limited_to_read_cannot_rename(self):
        token = self.client.post(
            "/api/v1/tokens", json={"scope": "read", "name": "ro"}, headers=self.h()
        )

        self.assertEqual(token.status_code, 201, token.text)
        res = self.patch({"name": "Nope"}, headers=self.h(token.json()["token"]))

        self.assertEqual(res.status_code, 403, res.text)

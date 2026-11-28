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


class OrganizationSlugTest(GateCase):
    def patch(self, body, headers=None):
        return self.client.patch(
            "/api/v1/organization",
            json=body,
            headers=headers or {**self.h(), "X-Organization": self.org["id"]},
        )

    def me(self, wanted):
        return self.client.get(
            "/api/v1/me", headers={**self.h(), "X-Organization": wanted}
        ).json()["organization"]

    def other_org(self, slug):
        res = self.client.post(
            "/api/auth/organizations",
            json={"name": slug.title(), "slug": slug},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 201, res.text)

        return res.json()

    def test_the_slug_changes_and_the_old_one_keeps_resolving(self):
        res = self.patch({"slug": "acme-inc"})

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["slug"], "acme-inc")
        self.assertEqual(res.json()["name"], "Acme")
        self.other_org("beta")
        for wanted in ("acme", "acme-inc", self.org["id"]):
            found = self.me(wanted)
            self.assertEqual(
                (found["id"], found["slug"]), (self.org["id"], "acme-inc"), wanted
            )

    def test_name_and_slug_change_together(self):
        res = self.patch({"name": "Acme Inc", "slug": "acme-inc"})

        self.assertEqual(
            res.json(),
            {"id": self.org["id"], "name": "Acme Inc", "slug": "acme-inc"},
        )

    def test_every_slug_it_had_keeps_working(self):
        self.patch({"slug": "second"})
        self.patch({"slug": "third"})
        self.other_org("beta")

        for wanted in ("acme", "second", "third"):
            self.assertEqual(self.me(wanted)["id"], self.org["id"], wanted)

    def test_an_organization_can_take_a_previous_slug_back(self):
        self.patch({"slug": "second"})

        self.assertEqual(self.patch({"slug": "acme"}).status_code, 200)
        self.assertEqual(self.me("second")["id"], self.org["id"])

        from app.core.db.models import OrganizationSlugAlias

        with self.app.state.db.session() as s:
            self.assertEqual(
                sorted(a.slug for a in s.query(OrganizationSlugAlias)), ["second"]
            )

    def test_the_slug_must_be_lowercase_words(self):
        for slug in ("Acme", "a", "-acme", "acme-", "ac me", "acme_inc", "x" * 64):
            self.assertEqual(self.patch({"slug": slug}).status_code, 422, slug)

        self.assertEqual(self.patch({"slug": "x" * 63}).status_code, 200)

    def test_a_reserved_slug_is_refused(self):
        res = self.patch({"slug": "admin"})

        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("reserved", res.json()["detail"])

    def test_a_slug_in_use_is_refused(self):
        self.other_org("beta")

        self.assertEqual(self.patch({"slug": "beta"}).status_code, 409)

    def test_a_slug_another_organization_used_to_have_is_refused(self):
        beta = self.other_org("beta")
        moved = self.client.patch(
            "/api/v1/organization",
            json={"slug": "beta-two"},
            headers={**self.h(), "X-Organization": beta["id"]},
        )
        self.assertEqual(moved.status_code, 200, moved.text)

        self.assertEqual(self.patch({"slug": "beta"}).status_code, 409)
        taken = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        )
        self.assertEqual(taken.status_code, 409, taken.text)

    def test_the_operator_cli_resolves_an_old_slug(self):
        from app.core.auth.secrets import Secrets
        from app.services.auth.operators import Operators

        self.patch({"slug": "acme-inc"})

        with self.app.state.db.session() as s:
            found = Operators(s, Secrets("s3cret")).organization_by_slug("acme")

            self.assertEqual(found.id, self.org["id"])

    def test_removing_the_organization_removes_its_aliases(self):
        from app.core.db.models import OrganizationSlugAlias

        self.patch({"slug": "acme-inc"})
        res = self.client.delete(
            f"/api/v1/organizations/{self.org['id']}",
            params={"confirm": "acme-inc"},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 204, res.text)
        with self.app.state.db.session() as s:
            self.assertEqual(s.query(OrganizationSlugAlias).count(), 0)

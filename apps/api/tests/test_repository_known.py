"""Whether a repository is an app in one of the caller's organizations, whatever the token reaches: the CLI asks it to refuse a local deploy of a checkout its token cannot see. Another organization's repositories are never known."""

from __future__ import annotations

from tests.roles import ROLES, RoleCase

KNOWN = "/api/v1/repositories/known"


class RepositoryKnownTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import RegistryEntry

        registry_id = self.register()

        with self.app.state.db.session() as s:
            s.get(RegistryEntry, registry_id).url = "https://github.com/Acme/Orders.git"

    def ask(self, repository: str = "acme/orders", token=None, **headers):
        return self.client.get(
            KNOWN,
            params={"repository": repository},
            headers={**self.h(token), **headers},
        )

    def test_every_role_learns_the_repository_is_an_app_and_nothing_more(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.ask()

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(res.json(), {"known": True})

    def test_any_spelling_of_the_remote_matches(self):
        for repository in (
            "ACME/orders",
            "git@github.com:acme/orders.git",
            "https://github.com/acme/orders",
        ):
            with self.subTest(repository=repository):
                self.assertEqual(self.ask(repository).json(), {"known": True})

    def test_a_repository_no_app_has_is_unknown(self):
        self.assertEqual(self.ask("acme/other").json(), {"known": False})

    def test_a_token_limited_elsewhere_still_learns_it_is_known(self):
        from app.core.db.models import App, Project

        with self.app.state.db.session() as s:
            s.add(
                Project(id="p2", organization_id=self.org["id"], name="Ops", slug="ops")
            )
            s.flush()
            s.add(App(id="a2", project_id="p2", registry_id="r-ops", name="ops"))

        tokens = {
            scope: self.token(scope)
            for scope in ("read project:p2", "read write release project:p2 app:a2")
        }
        beta = self.client.post(
            "/api/auth/organizations",
            json={"name": "Beta", "slug": "beta"},
            headers=self.h(),
        ).json()
        scope = f"read write org:{beta['id']}"
        tokens[scope] = self.client.post(
            "/api/v1/tokens",
            json={"scope": scope, "name": "t"},
            headers={**self.h(), "X-Organization": beta["id"]},
        ).json()["token"]

        for scope, token in tokens.items():
            with self.subTest(scope=scope):
                res = self.ask(token=token)

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(res.json(), {"known": True})

    def test_another_organizations_user_never_learns_it_exists(self):
        bob = self.outsider()

        for headers in ({}, {"X-Organization": self.org["id"]}):
            with self.subTest(headers=headers):
                res = self.ask(token=bob, **headers)

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(res.json(), {"known": False})

    def test_an_anonymous_call_is_refused(self):
        res = self.client.get(KNOWN, params={"repository": "acme/orders"})

        self.assertEqual(res.status_code, 401, res.text)

    def test_a_repository_is_required(self):
        self.assertEqual(self.client.get(KNOWN, headers=self.h()).status_code, 422)

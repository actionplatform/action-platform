"""The secrets service and its stores on a database: the catalog writes per scope, the connections keep the default, the services registry knows the secrets kind."""

from __future__ import annotations

import unittest

from tests.secrets_support import VALUE, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class StoreTest(SecretsCase):
    def test_taken_names_the_scopes_another_secret_holds(self):
        from app.modules.services.repositories.secrets import SecretStore

        self.ready()
        first = self.created(scopes=("prod",))

        with self.app.state.db.session() as s:
            store = SecretStore(s)

            self.assertEqual(
                store.taken("a1", "DB_URL", ["dev", "prod"], None), ["prod"]
            )
            self.assertEqual(store.taken("a1", "DB_URL", ["prod"], first["id"]), [])
            self.assertEqual(store.app_scopes("a1"), {"dev", "prod"})
            self.assertEqual(store.count_of_app("a1"), 1)

    def test_a_new_default_clears_the_old_one(self):
        from app.modules.services.repositories.secrets import ConnectionStore

        first = self.connect()
        second = self.connect(name="Other")

        with self.app.state.db.session() as s:
            store = ConnectionStore(s)
            store.make_default(store.get(self.org["id"], second["id"]))

            self.assertEqual(store.default_of(self.org["id"]).id, second["id"])
            self.assertFalse(store.get(self.org["id"], first["id"]).is_default)
            self.assertIsNone(store.get("another-org", second["id"]))


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CatalogServiceTest(SecretsCase):
    def catalog(self, s):
        from app.modules.services.services.secrets import BackendFactory, SecretsCatalog

        return SecretsCatalog(s, BackendFactory())

    def test_create_writes_the_value_and_returns_states_only(self):
        from pydantic import SecretStr

        from app.modules.services.schemas.secrets import SecretRequest

        self.connect()

        with self.app.state.db.session() as s:
            secret, scopes = self.catalog(s).create(
                self.org["id"],
                "a1",
                SecretRequest(name="API_KEY", value=SecretStr(VALUE), scopes=["dev"]),
                self.user_id,
            )
            states = [(row.scope, row.state, row.version) for row in scopes]

        self.assertEqual(states, [("dev", "applied", 1)])
        self.assertEqual(self.backend.values[("", "a1", "dev", "API_KEY")], VALUE)

    def test_a_backend_error_is_redacted_of_the_value(self):
        from pydantic import SecretStr

        from app.modules.services.schemas.secrets import SecretRequest

        self.connect()

        def leaky(self, ref, value):
            raise RuntimeError(f"refused {value}")

        original = self.backend.put
        self.backend.put = leaky

        try:
            with self.app.state.db.session() as s:
                _, scopes = self.catalog(s).create(
                    self.org["id"],
                    "a1",
                    SecretRequest(name="K", value=SecretStr(VALUE), scopes=["dev"]),
                    self.user_id,
                )
                error = scopes[0].error
        finally:
            self.backend.put = original

        self.assertNotIn(VALUE, error)
        self.assertIn("RuntimeError", error)

    def test_a_retry_without_any_applied_scope_asks_for_the_value(self):
        from app.core.errors import Unprocessable

        self.ready()
        self.backend.refused.update({"dev", "prod"})
        secret = self.created()
        self.backend.refused.clear()

        with self.app.state.db.session() as s:
            with self.assertRaises(Unprocessable):
                self.catalog(s).retry("a1", secret["id"], "prod", None, self.user_id)

            _, scopes = self.catalog(s).retry(
                "a1", secret["id"], "prod", "given", self.user_id
            )

        self.assertEqual({r.scope: r.state for r in scopes}["prod"], "applied")
        self.assertEqual(self.backend.values[("", "a1", "prod", "DB_URL")], "given")


class RegistryTest(unittest.TestCase):
    def test_the_secrets_kind_registers_itself(self):
        import app.modules.services.services.secrets  # noqa: F401
        from app.modules.services.services import kind_of

        found = kind_of("secrets")

        self.assertEqual(found.providers, ("platform",))

    def test_an_unknown_kind_is_not_found(self):
        from app.core.errors import NotFound
        from app.modules.services.services import kind_of

        with self.assertRaises(NotFound):
            kind_of("nope")


if __name__ == "__main__":
    unittest.main()

"""The secrets routes: connections of the organization, the service an app enables, the catalog per scope with retry, who may write, and that no answer ever carries a value."""

from __future__ import annotations

import json
import unittest

from tests.secrets_support import APP, CONNECTIONS, SECRETS, VALUE, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ConnectionsTest(SecretsCase):
    def test_the_first_connection_is_the_default_and_lists_the_backends(self):
        first = self.connect()
        second = self.connect(name="Other")
        listed = self.client.get(CONNECTIONS, headers=self.h()).json()

        self.assertTrue(first["is_default"])
        self.assertFalse(second["is_default"])
        self.assertEqual([b["slug"] for b in listed["backends"]], [self.backend.slug])
        self.assertEqual(listed["items"][0]["id"], first["id"])

    def test_making_another_default_moves_it(self):
        first = self.connect()
        second = self.connect(name="Other")
        res = self.client.post(
            f"{CONNECTIONS}/{second['id']}/default", headers=self.h()
        )
        listed = self.client.get(CONNECTIONS, headers=self.h()).json()["items"]

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            {c["id"]: c["is_default"] for c in listed},
            {first["id"]: False, second["id"]: True},
        )

    def test_an_unknown_plugin_is_refused(self):
        res = self.client.post(
            CONNECTIONS, json={"plugin": "nope", "name": "x"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 422, res.text)

    def test_the_test_keeps_the_answer_on_the_connection(self):
        row = self.connect()
        res = self.client.post(f"{CONNECTIONS}/{row['id']}/test", headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["status"], "connected")
        self.assertEqual(res.json()["connection"]["state"], "connected")

    def test_only_an_organization_manager_handles_connections(self):
        self.as_role("maintainer")

        self.assertEqual(
            self.client.get(CONNECTIONS, headers=self.h()).status_code, 403
        )

    def test_the_default_is_not_deleted_while_another_exists(self):
        first = self.connect()
        self.connect(name="Other")
        res = self.client.delete(f"{CONNECTIONS}/{first['id']}", headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)

    def test_a_connection_holding_values_is_not_deleted(self):
        row = self.connect()
        self.enable()
        self.created()
        res = self.client.delete(f"{CONNECTIONS}/{row['id']}", headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ServiceTest(SecretsCase):
    def test_a_secret_needs_the_service_enabled(self):
        self.connect()
        res = self.create()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()["detail"]["code"], "service_disabled")

    def test_service_add_records_the_manifest_and_enables_it(self):
        res = self.client.post(APP, json={"name": "secrets"}, headers=self.h())
        listed = self.client.get(APP, headers=self.h()).json()
        manifest = self.client.get(
            "/api/v1/projects/p1/apps/a1/manifest", headers=self.h()
        ).json()

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["provider"], "platform")
        self.assertEqual([s["kind"] for s in listed["items"]], ["secrets"])
        self.assertIn('[services]\nsecrets = "platform"', manifest["content"])

    def test_the_app_lists_what_it_enabled_and_what_it_could(self):
        self.enable()
        listed = self.client.get(APP, headers=self.h()).json()

        self.assertEqual([s["kind"] for s in listed["items"]], ["secrets"])
        self.assertIn("secrets", [k["kind"] for k in listed["available"]])

    def test_the_service_is_not_disabled_while_the_app_keeps_a_secret(self):
        self.ready()
        self.created()

        self.assertEqual(
            self.client.delete(APP + "/secrets", headers=self.h()).status_code, 409
        )

    def test_a_secret_needs_a_connection(self):
        self.enable()
        res = self.create()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()["detail"]["code"], "secrets_no_connection")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CatalogTest(SecretsCase):
    def test_a_secret_is_written_to_each_scope(self):
        self.ready()
        secret = self.created()

        self.assertEqual(self.states(secret), {"dev": "applied", "prod": "applied"})
        self.assertEqual(
            self.backend.values,
            {("", "a1", "dev", "DB_URL"): VALUE, ("", "a1", "prod", "DB_URL"): VALUE},
        )

    def test_a_name_never_holds_one_scope_twice(self):
        self.ready()
        self.created(scopes=("prod",))

        self.assertEqual(self.create(scopes=("prod",)).status_code, 409)
        self.assertEqual(self.create(scopes=("dev",)).status_code, 201)

    def test_an_unknown_scope_is_refused(self):
        self.ready()

        self.assertEqual(self.create(scopes=("staging",)).status_code, 422)

    def test_a_refused_scope_fails_alone_and_a_retry_copies_the_value(self):
        self.ready()
        self.backend.refused.add("prod")
        secret = self.created()

        self.assertEqual(self.states(secret), {"dev": "applied", "prod": "failed"})

        self.backend.refused.clear()
        res = self.client.post(
            f"{SECRETS}/{secret['id']}/scopes/prod/retry", json={}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.states(res.json()), {"dev": "applied", "prod": "applied"})
        self.assertEqual(self.backend.values[("", "a1", "prod", "DB_URL")], VALUE)

    def test_an_overwrite_is_a_new_version_and_drops_a_scope_left_out(self):
        self.ready()
        secret = self.created()
        res = self.client.put(
            f"{SECRETS}/{secret['id']}",
            json={"value": "new", "scopes": ["dev"]},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["version"], 2)
        self.assertEqual(self.backend.values, {("", "a1", "dev", "DB_URL"): "new"})

    def test_a_delete_removes_every_value(self):
        self.ready()
        secret = self.created()
        res = self.client.delete(f"{SECRETS}/{secret['id']}", headers=self.h())

        self.assertEqual(res.status_code, 204, res.text)
        self.assertEqual(self.backend.values, {})
        self.assertEqual(
            self.client.get(SECRETS, headers=self.h()).json(), {"items": []}
        )

    def test_a_refused_scope_keeps_the_secret_until_deleted_again(self):
        self.ready()
        secret = self.created()
        self.backend.refused.add("prod")
        refused = self.client.delete(f"{SECRETS}/{secret['id']}", headers=self.h())

        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertEqual(self.states(refused.json()), {"prod": "failed"})
        self.assertNotIn(("", "a1", "dev", "DB_URL"), self.backend.values)

        self.backend.refused.clear()
        again = self.client.delete(f"{SECRETS}/{secret['id']}", headers=self.h())

        self.assertEqual(again.status_code, 204, again.text)
        self.assertEqual(self.backend.values, {})

    def test_a_write_after_the_default_moved_clears_the_old_copy(self):
        self.ready()
        secret = self.created(scopes=("dev",))
        other = self.connect(name="Other", account="222", default=True)
        res = self.client.put(
            f"{SECRETS}/{secret['id']}", json={"value": "new"}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(other["is_default"])
        self.assertEqual(self.backend.values, {("222", "a1", "dev", "DB_URL"): "new"})

    def test_every_write_is_logged(self):
        self.ready()
        secret = self.created()
        self.client.delete(f"{SECRETS}/{secret['id']}", headers=self.h())
        log = self.client.get(SECRETS + "/access-log", headers=self.h()).json()

        self.assertEqual(
            sorted((row["action"], row["scope"]) for row in log["items"]),
            [("created", "dev"), ("created", "prod"), ("deleted", "")],
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class NeverReturnedTest(SecretsCase):
    def test_no_answer_carries_the_value(self):
        self.ready()
        self.backend.refused.add("prod")
        secret = self.created()
        answers = [
            secret,
            self.client.get(SECRETS, headers=self.h()).json(),
            self.client.get(f"{SECRETS}/{secret['id']}", headers=self.h()).json(),
            self.client.get(SECRETS + "/access-log", headers=self.h()).json(),
            self.client.put(
                f"{SECRETS}/{secret['id']}", json={"value": VALUE}, headers=self.h()
            ).json(),
        ]

        for answer in answers:
            self.assertNotIn(VALUE, json.dumps(answer))

    def test_the_database_never_keeps_the_value(self):
        from sqlalchemy import text

        self.ready()
        self.created()

        with self.app.state.db.engine.connect() as c:
            tables = [
                "app_service",
                "secret_connection",
                "secret",
                "secret_scope",
                "secret_access_log",
            ]
            dumped = json.dumps(
                [
                    [list(r) for r in c.execute(text(f'SELECT * FROM "{t}"'))]
                    for t in tables
                ],
                default=str,
            )

        self.assertNotIn(VALUE, dumped)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class PermissionsTest(SecretsCase):
    def test_writing_takes_secrets_manage(self):
        self.ready()

        for role, status in (
            ("developer", 403),
            ("viewer", 403),
            ("teamless", 404),
            ("deployer", 201),
        ):
            with self.subTest(role=role):
                self.as_role(role)
                res = self.create(name=f"K_{role.upper()}", scopes=("dev",))

                self.assertEqual(res.status_code, status, res.text)

    def test_a_developer_reads_the_catalog(self):
        self.ready()
        self.created()
        self.as_role("developer")

        self.assertEqual(self.client.get(SECRETS, headers=self.h()).status_code, 200)


if __name__ == "__main__":
    unittest.main()

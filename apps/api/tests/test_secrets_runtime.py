from __future__ import annotations

import hashlib
import unittest
from unittest import mock

from tests.secrets_support import SECRETS, VALUE, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOKENS = SECRETS + "/runtime-tokens"
RUNTIME = "/api/v1/runtime/secrets"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RuntimeTokensTest(SecretsCase):
    def issue(self, scope: str = "dev", **body) -> dict:
        res = self.client.post(TOKENS, json={"scope": scope, **body}, headers=self.h())
        assert res.status_code == 201, res.text

        return res.json()

    def test_the_token_is_answered_once_and_kept_as_a_digest(self):
        self.ready()
        issued = self.issue(name="web")
        listed = self.client.get(TOKENS, headers=self.h()).json()["items"]

        from app.modules.services.models.secrets import RuntimeToken

        with self.app.state.db.session() as s:
            row = s.get(RuntimeToken, issued["id"])
            digest, prefix = row.digest, row.prefix

        self.assertTrue(issued["token"].startswith("apsr_"))
        self.assertEqual(issued["prefix"], issued["token"][:12])
        self.assertEqual((issued["name"], issued["scope"]), ("web", "dev"))
        self.assertEqual(digest, hashlib.sha256(issued["token"].encode()).hexdigest())
        self.assertEqual(prefix, issued["prefix"])
        self.assertEqual([t["id"] for t in listed], [issued["id"]])
        self.assertNotIn("token", listed[0])
        self.assertNotIn(issued["token"], str(listed))

    def test_a_token_names_a_scope_of_the_app(self):
        self.ready()
        res = self.client.post(TOKENS, json={"scope": "qa"}, headers=self.h())

        self.assertEqual(res.status_code, 422, res.text)

    def test_issuing_needs_the_service_enabled(self):
        self.connect()
        res = self.client.post(TOKENS, json={"scope": "dev"}, headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()["detail"]["code"], "service_disabled")

    def test_only_secrets_managers_issue_and_revoke(self):
        self.ready()
        issued = self.issue()
        self.as_role("viewer")

        self.assertEqual(
            self.client.post(
                TOKENS, json={"scope": "dev"}, headers=self.h()
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"{TOKENS}/{issued['id']}", headers=self.h()
            ).status_code,
            403,
        )

    def test_revoking_twice_keeps_the_first_moment(self):
        self.ready()
        issued = self.issue()
        first = self.client.delete(f"{TOKENS}/{issued['id']}", headers=self.h())
        listed = self.client.get(TOKENS, headers=self.h()).json()["items"]
        again = self.client.delete(f"{TOKENS}/{issued['id']}", headers=self.h())
        after = self.client.get(TOKENS, headers=self.h()).json()["items"]

        self.assertEqual((first.status_code, again.status_code), (204, 204))
        self.assertIsNotNone(listed[0]["revoked_at"])
        self.assertEqual(after[0]["revoked_at"], listed[0]["revoked_at"])

    def test_an_unknown_token_is_not_found(self):
        self.ready()

        self.assertEqual(
            self.client.delete(f"{TOKENS}/nope", headers=self.h()).status_code, 404
        )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RuntimeReadTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.created(name="DB_URL", scopes=("dev", "prod"))
        self.created(name="API_KEY", scopes=("prod",), value="prod-only")
        self.token = self.client.post(
            TOKENS, json={"scope": "dev"}, headers=self.h()
        ).json()

    def read(self, path: str = "", token: str | None = None):
        bearer = self.token["token"] if token is None else token

        return self.client.get(
            RUNTIME + path, headers={"Authorization": f"Bearer {bearer}"}
        )

    def test_the_token_reads_its_scope_only(self):
        res = self.read()

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertEqual(
            res.json(),
            {
                "app_id": "a1",
                "scope": "dev",
                "items": [{"name": "DB_URL", "version": 1, "value": VALUE}],
            },
        )

    def test_one_secret_by_name(self):
        res = self.read("/DB_URL")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual([i["value"] for i in res.json()["items"]], [VALUE])

    def test_a_secret_of_another_scope_is_not_found(self):
        self.assertEqual(self.read("/API_KEY").status_code, 404)

    def test_a_missing_unknown_or_revoked_token_is_refused(self):
        self.client.delete(f"{TOKENS}/{self.token['id']}", headers=self.h())

        self.assertEqual(self.client.get(RUNTIME).status_code, 401)
        self.assertEqual(self.read(token="apsr_unknown").status_code, 401)
        self.assertEqual(self.read().status_code, 401)
        self.assertEqual(self.read().json()["detail"]["code"], "secrets_runtime_token")

    def test_a_session_does_not_read_values(self):
        res = self.client.get(RUNTIME, headers=self.h())

        self.assertEqual(res.status_code, 401, res.text)

    def test_every_read_is_logged_and_the_token_marked_used(self):
        self.read()
        self.read("/DB_URL")
        log = self.client.get(SECRETS + "/access-log", headers=self.h()).json()
        token = self.client.get(TOKENS, headers=self.h()).json()["items"][0]
        reads = [row for row in log["items"] if row["action"] == "read"]

        self.assertEqual(len(reads), 2)
        self.assertEqual({row["outcome"] for row in reads}, {"applied"})
        self.assertTrue(all(self.token["prefix"] in row["detail"] for row in reads))
        self.assertIsNotNone(token["last_used_at"])
        self.assertNotIn(VALUE, str(log))

    def test_a_backend_failure_answers_502_and_is_logged(self):
        self.backend.refused.add("dev")
        res = self.read()
        log = self.client.get(SECRETS + "/access-log", headers=self.h()).json()
        failed = [row for row in log["items"] if row["action"] == "read"]

        self.assertEqual(res.status_code, 502, res.text)
        self.assertEqual(res.json()["detail"]["code"], "secrets_backend")
        self.assertNotIn(VALUE, res.text)
        self.assertEqual([row["outcome"] for row in failed], ["failed"])

    def test_reads_are_rate_limited_per_token(self):
        from app.api.ratelimit import RateLimiter

        with mock.patch(
            "app.modules.services.api.secrets.runtime.LIMITER",
            RateLimiter("runtime-read", 1, 60),
        ):
            first = self.read()
            second = self.read()

        self.assertEqual((first.status_code, second.status_code), (200, 429))
        self.assertEqual(second.json()["detail"]["code"], "secrets_rate_limited")

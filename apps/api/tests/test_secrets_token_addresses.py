from __future__ import annotations

import unittest
from unittest import mock

from tests.secrets_support import SECRETS, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOKENS = SECRETS + "/runtime-tokens"
RUNTIME = "/api/v1/runtime/secrets"
AUDIT = "/api/v1/audit-events"
KIND = "runtime_token.new_address"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TokenAddressesTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.created(name="DB_URL", scopes=("dev",))
        self.token = self.client.post(
            TOKENS, json={"scope": "dev"}, headers=self.h()
        ).json()

    def read(self, address: str):
        with mock.patch("app.api.client_address._trusted", return_value=True):
            return self.client.get(
                RUNTIME,
                headers={
                    "Authorization": f"Bearer {self.token['token']}",
                    "X-Forwarded-For": address,
                },
            )

    def listed(self) -> dict:
        return self.client.get(TOKENS, headers=self.h()).json()["items"][0]

    def events(self) -> list[dict]:
        items = self.client.get(AUDIT, headers=self.h()).json()["items"]

        return [e for e in items if e["kind"] == KIND]

    def test_the_list_shows_when_and_from_where_the_token_was_last_used(self):
        before = self.listed()
        self.read("10.0.0.1")
        after = self.listed()

        self.assertIsNone(before["last_address"])
        self.assertEqual(after["last_address"], "10.0.0.1")
        self.assertIsNotNone(after["last_used_at"])

    def test_each_new_address_is_audited_once(self):
        self.read("10.0.0.1")
        self.read("10.0.0.1")
        self.read("203.0.113.9")

        events = self.events()
        payloads = sorted(
            (e["payload"]["address"], e["payload"]["first_use"]) for e in events
        )

        self.assertEqual(payloads, [("10.0.0.1", True), ("203.0.113.9", False)])
        self.assertTrue(all(self.token["prefix"] in e["subject"] for e in events))
        self.assertEqual(self.listed()["last_address"], "203.0.113.9")

    def test_audit_lines_never_hold_a_value(self):
        self.read("10.0.0.1")

        log = self.client.get(SECRETS + "/access-log", headers=self.h()).text
        audit = self.client.get(AUDIT, headers=self.h()).text

        from tests.secrets_support import VALUE

        self.assertNotIn(VALUE, log)
        self.assertNotIn(VALUE, audit)

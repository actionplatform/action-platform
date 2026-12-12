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
TRUSTED = "app.api.client_address._trusted"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TokenNetworksTest(SecretsCase):
    def setUp(self):
        super().setUp()
        self.ready()
        self.created(name="DB_URL", scopes=("dev",))

    def issue(self, cidrs):
        return self.client.post(
            TOKENS, json={"scope": "dev", "allowed_cidrs": cidrs}, headers=self.h()
        )

    def read(self, token: str, address: str):
        with mock.patch(TRUSTED, return_value=True):
            return self.client.get(
                RUNTIME,
                headers={
                    "Authorization": f"Bearer {token}",
                    "X-Forwarded-For": address,
                },
            )

    def log(self) -> list[dict]:
        return self.client.get(SECRETS + "/access-log", headers=self.h()).json()[
            "items"
        ]

    def test_networks_are_kept_in_canonical_form_and_listed(self):
        issued = self.issue(["10.1.2.3/8", "10.0.0.0/8", "2001:db8::1"]).json()
        listed = self.client.get(TOKENS, headers=self.h()).json()["items"][0]

        self.assertEqual(issued["allowed_cidrs"], ["10.0.0.0/8", "2001:db8::1/128"])
        self.assertEqual(listed["allowed_cidrs"], issued["allowed_cidrs"])

    def test_an_entry_that_is_no_network_is_refused(self):
        res = self.issue(["10.0.0.0/8", "office"])

        self.assertEqual(res.status_code, 422, res.text)
        self.assertIn("office", res.text)

    def test_a_read_inside_the_networks_answers(self):
        token = self.issue(["10.0.0.0/8"]).json()["token"]

        self.assertEqual(self.read(token, "10.4.5.6").status_code, 200)

    def test_a_read_from_outside_answers_403_and_is_audited(self):
        token = self.issue(["10.0.0.0/8"]).json()

        res = self.read(token["token"], "203.0.113.9")
        refused = [row for row in self.log() if row["action"] == "refused"]

        self.assertEqual(res.status_code, 403, res.text)
        self.assertEqual(res.json()["detail"]["code"], "secrets_address_refused")
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertNotIn("value", res.text)
        self.assertEqual(len(refused), 1)
        self.assertIn(token["prefix"], refused[0]["detail"])
        self.assertIn("203.0.113.9", refused[0]["detail"])

    def test_no_networks_means_anywhere(self):
        token = self.issue([]).json()

        self.assertEqual(token["allowed_cidrs"], [])
        self.assertEqual(self.read(token["token"], "203.0.113.9").status_code, 200)

    def test_an_untrusted_peer_cannot_claim_an_address(self):
        token = self.issue(["10.0.0.0/8"]).json()["token"]

        res = self.client.get(
            RUNTIME,
            headers={"Authorization": f"Bearer {token}", "X-Forwarded-For": "10.0.0.1"},
        )

        self.assertEqual(res.status_code, 403, res.text)

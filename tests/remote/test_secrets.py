from __future__ import annotations

import unittest

from action_platform.remote import client

TOKEN = {
    "id": "t1",
    "name": "web",
    "scope": "prod",
    "prefix": "apsr_abcdefg",
    "created_at": "2026-12-01T00:00:00",
    "expires_at": "2026-12-31T00:00:00",
    "token": "apsr_abcdefg-rest",
}


class Recorded(client.Remote):
    def __init__(self) -> None:
        super().__init__("https://p.example", "tok")
        self.sent: list[tuple] = []
        self.answer: object = {}

    def _call(self, method, path, body=None, organization=None, timeout=60, **query):
        self.sent.append((method, path, body, organization))

        return self.answer


class RuntimeTokenExpiryTest(unittest.TestCase):
    def setUp(self):
        self.remote = Recorded()

    def test_issuing_sends_the_expiry_and_reads_it_back(self):
        self.remote.answer = TOKEN

        issued = self.remote.issue_runtime_token("p1", "a1", "prod", "web", 30)

        self.assertEqual(issued.expires_at.day, 31)
        self.assertEqual(
            self.remote.sent[0][2],
            {
                "scope": "prod",
                "name": "web",
                "expires_in_days": 30,
                "allowed_cidrs": [],
            },
        )

    def test_the_policy_is_read_and_set_on_the_organization(self):
        self.remote.answer = {"runtime_token_max_days": 90}

        read = self.remote.secret_policy("acme")
        changed = self.remote.set_secret_policy(None, "acme")

        self.assertEqual(read.runtime_token_max_days, 90)
        self.assertEqual(changed.runtime_token_max_days, 90)
        self.assertEqual(
            self.remote.sent,
            [
                ("GET", "services/secrets/policy", None, "acme"),
                (
                    "PUT",
                    "services/secrets/policy",
                    {"runtime_token_max_days": None},
                    "acme",
                ),
            ],
        )


class RuntimeTokenNetworksTest(unittest.TestCase):
    def test_issuing_sends_the_networks_and_reads_them_back(self):
        remote = Recorded()
        remote.answer = {**TOKEN, "allowed_cidrs": ["10.0.0.0/8"]}

        issued = remote.issue_runtime_token(
            "p1", "a1", "prod", allowed_cidrs=["10.0.0.0/8"]
        )

        self.assertEqual(issued.allowed_cidrs, ["10.0.0.0/8"])
        self.assertEqual(remote.sent[0][2]["allowed_cidrs"], ["10.0.0.0/8"])


CONNECTION = {
    "id": "c1",
    "plugin": "aws-ssm",
    "name": "Main",
    "account": "",
    "region": "",
    "role": "",
    "options": {},
    "is_default": True,
    "state": "connected",
    "detail": "",
    "created_at": "2026-12-01T00:00:00",
    "updated_at": "2026-12-01T00:00:00",
}


class SecretConnectionsTest(unittest.TestCase):
    def setUp(self):
        self.remote = Recorded()

    def listed(self, checked_at: object) -> dict:
        self.remote.answer = {
            "items": [{**CONNECTION, "checked_at": checked_at}],
            "backends": [],
        }

        return self.remote.secret_connections().model_dump(mode="json")["items"][0]

    def test_a_naive_checked_at_reads_as_utc(self):
        self.assertEqual(
            self.listed("2026-12-01T10:00:00")["checked_at"],
            "2026-12-01T10:00:00Z",
        )

    def test_a_checked_at_that_is_not_a_date_reads_as_none(self):
        for legacy in ("", "never", 0):
            self.assertIsNone(self.listed(legacy)["checked_at"])

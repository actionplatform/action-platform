"""The services listing counts what each enabled service keeps, with aggregates, and only for callers who can view it."""

from __future__ import annotations

import unittest

from tests.secrets_support import APP, SecretsCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ServiceSummaryTest(SecretsCase):
    def listed(self) -> dict:
        res = self.client.get(APP, headers=self.h())
        assert res.status_code == 200, res.text

        return res.json()

    def test_an_enabled_service_without_secrets_counts_zero(self):
        self.ready()
        item = self.listed()["items"][0]

        self.assertEqual(item["kind"], "secrets")
        self.assertEqual(item["summary"], {"secrets": 0, "scopes": 0})

    def test_secrets_and_distinct_scopes_are_counted(self):
        self.ready()
        self.created(name="DB_URL", scopes=("dev", "prod"))
        self.created(name="API_KEY", scopes=("dev",))

        self.assertEqual(
            self.listed()["items"][0]["summary"], {"secrets": 2, "scopes": 2}
        )

    def test_the_count_carries_no_name_or_value(self):
        self.ready()
        self.created(name="HIDDEN_NAME")

        self.assertNotIn("HIDDEN_NAME", self.client.get(APP, headers=self.h()).text)

    def test_a_caller_who_cannot_view_secrets_gets_no_counts(self):
        self.ready()
        self.created()
        self.as_role("viewer")

        res = self.client.get(APP, headers=self.h())

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["items"][0]["summary"], {})

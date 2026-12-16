from __future__ import annotations

import unittest

from app.core.shared.urls import web_url
from tests.test_access import GateCase


class WebUrlTest(unittest.TestCase):
    def test_http_and_https_pass_trimmed(self):
        self.assertEqual(
            web_url(" https://chat.example.com/c/ops "),
            "https://chat.example.com/c/ops",
        )
        self.assertEqual(web_url("http://example.com"), "http://example.com")

    def test_empty_is_none(self):
        self.assertIsNone(web_url(None))
        self.assertIsNone(web_url("  "))

    def test_other_schemes_and_hostless_urls_are_refused(self):
        for bad in (
            "javascript:alert(1)",
            "ftp://example.com",
            "https://",
            "example.com",
            "//example.com",
        ):
            with self.assertRaises(ValueError, msg=bad):
                web_url(bad)


class TeamContactsTest(GateCase):
    def setUp(self):
        super().setUp()
        self.team = self.client.post(
            "/api/v1/teams", json={"name": "Core"}, headers=self.h()
        ).json()["id"]

    def update(self, **body):
        return self.client.put(
            f"/api/v1/teams/{self.team}",
            json={"name": "Core", **body},
            headers=self.h(),
        )

    def row(self) -> dict:
        rows = self.client.get("/api/v1/teams", headers=self.h()).json()
        rows = rows["items"] if isinstance(rows, dict) else rows

        return next(r for r in rows if r["id"] == self.team)

    def test_a_new_team_has_no_contacts(self):
        row = self.row()

        self.assertIsNone(row["oncall"])
        self.assertIsNone(row["support_name"])
        self.assertIsNone(row["support_url"])

    def test_the_contacts_are_stored_and_listed(self):
        saved = self.update(
            oncall=" Payments rotation ",
            support_name="#payments-help",
            support_url="https://chat.example.com/c/payments",
        )

        self.assertEqual(saved.status_code, 200, saved.text)
        row = self.row()
        self.assertEqual(row["oncall"], "Payments rotation")
        self.assertEqual(row["support_name"], "#payments-help")
        self.assertEqual(row["support_url"], "https://chat.example.com/c/payments")

    def test_a_request_that_leaves_them_out_keeps_them(self):
        self.update(oncall="Ana")

        self.assertEqual(self.update().status_code, 200)
        self.assertEqual(self.row()["oncall"], "Ana")

    def test_an_empty_value_clears_one(self):
        self.update(oncall="Ana", support_name="#help")
        self.update(oncall="")

        row = self.row()
        self.assertIsNone(row["oncall"])
        self.assertEqual(row["support_name"], "#help")

    def test_a_support_url_must_be_http_or_https(self):
        for bad in ("javascript:alert(1)", "ftp://example.com", "not a url"):
            refused = self.update(support_url=bad)

            self.assertEqual(refused.status_code, 400, bad)
            self.assertIn("support url", refused.json()["detail"])

        self.assertIsNone(self.row()["support_url"])

    def test_long_values_are_refused(self):
        self.assertEqual(self.update(oncall="x" * 201).status_code, 400)
        self.assertEqual(self.update(support_name="x" * 101).status_code, 400)

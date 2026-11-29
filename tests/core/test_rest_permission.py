from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core import github_permissions, rest
from tests.core.test_rest_budget import failure

API = "https://api.github.com"
REFUSED = {"message": "Resource not accessible by integration"}


class PermissionMappingTest(unittest.TestCase):
    def test_each_call_names_the_permission_it_needs(self):
        cases = [
            ("POST", f"{API}/repos/acme/web/issues", ("issues", "write")),
            ("GET", f"{API}/repos/acme/web/issues/4", ("issues", "read")),
            (
                "GET",
                f"{API}/repos/acme/web/commits/abc/check-runs?per_page=100",
                ("checks", "read"),
            ),
            ("GET", f"{API}/repos/acme/web/commits/abc/status", ("statuses", "read")),
            (
                "POST",
                f"{API}/repos/acme/web/actions/workflows/ci.yml/dispatches",
                ("actions", "write"),
            ),
            ("PUT", f"{API}/repos/acme/web/pulls/3/merge", ("pull_requests", "write")),
            ("POST", f"{API}/repos/acme/web/rulesets", ("administration", "write")),
            ("POST", f"{API}/repos/acme/web/git/refs", ("contents", "write")),
            ("GET", f"{API}/orgs/acme/teams", ("members", "read")),
            (
                "GET",
                "https://ghe.example/api/v3/repos/acme/web/issues",
                ("issues", "read"),
            ),
        ]

        for method, url, expected in cases:
            self.assertEqual(github_permissions.required(method, url), expected, url)

    def test_an_unknown_call_names_nothing(self):
        self.assertIsNone(github_permissions.required("GET", f"{API}/rate_limit"))

    def test_labels_read_like_the_settings_page(self):
        self.assertEqual(github_permissions.label("issues", "write"), "Issues (write)")
        self.assertEqual(github_permissions.label("checks", "read"), "Checks (read)")


class PermissionRefusalTest(unittest.TestCase):
    def call(self, method, url, body, code=403):
        with mock.patch.object(
            rest.destination, "urlopen", side_effect=failure(code, body)
        ):
            return rest.call(method, url, {})

    def test_a_refusal_by_the_integration_names_the_missing_permission(self):
        with self.assertRaises(rest.PermissionMissing) as caught:
            self.call("POST", f"{API}/repos/acme/web/issues", REFUSED)

        self.assertEqual(caught.exception.permission, "issues")
        self.assertEqual(caught.exception.level, "write")
        self.assertIn("Issues (write)", str(caught.exception))
        self.assertIn("→ 403", str(caught.exception))

    def test_an_unmapped_call_still_says_a_permission_is_missing(self):
        with self.assertRaises(rest.PermissionMissing) as caught:
            self.call("GET", f"{API}/rate_limit", REFUSED)

        self.assertIsNone(caught.exception.permission)
        self.assertIn("lacks a permission", str(caught.exception))

    def test_other_refusals_stay_plain(self):
        for code, body in [(403, {"message": "Forbidden"}), (401, REFUSED)]:
            with self.assertRaises(rest.ProviderError) as caught:
                self.call("POST", f"{API}/repos/acme/web/issues", body, code)

            self.assertNotIsInstance(caught.exception, rest.PermissionMissing)

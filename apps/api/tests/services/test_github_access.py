"""The GitHub App: what the manifest asks for, and what the access check says an installation lacks."""

import unittest
from unittest import mock

from app.services.integrations.hosts.access import AccessReport, Owner
from app.services.integrations.hosts.github import MANIFEST_PERMISSIONS, GithubProvider
from app.services.integrations.hosts.github_permissions import (
    explain,
    missing,
    problem,
)

FULL = dict(MANIFEST_PERMISSIONS)
URL = "https://github.com/organizations/stackin-io/settings/apps/action-platform-stackin/permissions"


class GithubAccessTest(unittest.TestCase):
    def test_manifest_asks_to_write_actions(self):
        self.assertEqual(MANIFEST_PERMISSIONS["actions"], "write")

    def test_manifest_asks_to_write_members(self):
        self.assertEqual(MANIFEST_PERMISSIONS["members"], "write")

    def test_installation_without_actions_is_reported(self):
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner(
                account="acme",
                kind="org",
                repositories="all",
                administration="write",
                contents="write",
                actions="none",
                permissions={**FULL, "actions": "none"},
            )
        )

        GithubProvider._check(report, "ada")

        self.assertEqual(len(report.problems), 1)
        self.assertIn('"Actions"', report.problems[0])
        self.assertIn("acme", report.problems[0])

    def test_installation_with_every_permission_is_clean(self):
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner(
                account="acme",
                kind="org",
                repositories="all",
                administration="write",
                contents="write",
                actions="write",
                permissions=FULL,
            )
        )

        GithubProvider._check(report, "ada")

        self.assertEqual(report.problems, [])

    def test_an_organization_installation_without_members_write_is_reported(self):
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner(
                account="acme",
                kind="org",
                repositories="all",
                administration="write",
                contents="write",
                actions="write",
                permissions={**FULL, "members": "read"},
            )
        )

        GithubProvider._check(report, "ada")

        self.assertEqual(len(report.problems), 1)
        self.assertIn('"Members" is read', report.problems[0])

    def test_manifest_asks_to_write_issues_and_read_checks(self):
        self.assertEqual(MANIFEST_PERMISSIONS["issues"], "write")
        self.assertEqual(MANIFEST_PERMISSIONS["checks"], "read")

    def test_an_existing_installation_without_the_new_permissions_is_told_so(self):
        old = {k: v for k, v in FULL.items() if k not in ("issues", "checks")}
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner("acme", "org", "all", "write", "write", "write", permissions=old)
        )

        GithubProvider._check(report, "ada", URL)

        self.assertEqual(len(report.problems), 1)
        text = report.problems[0]
        self.assertIn("Permissions missing: Issues (write), Checks (read)", text)
        self.assertIn(URL, text)
        self.assertIn("organization owner must accept", text)

    def test_a_read_grant_where_write_is_needed_counts_as_missing(self):
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner(
                "acme",
                "org",
                "all",
                "write",
                "write",
                "write",
                permissions={**FULL, "issues": "read"},
            )
        )

        GithubProvider._check(report, "ada")

        self.assertIn("Issues (write)", report.problems[0])
        self.assertNotIn("Checks", report.problems[0])

    def test_a_personal_installation_is_not_asked_for_organization_permissions(self):
        personal = {
            k: v
            for k, v in FULL.items()
            if k not in ("members", "organization_projects")
        }
        report = AccessReport(kind="github", login="ada")
        report.installations.append(
            Owner("ada", "user", "all", "write", "write", "write", permissions=personal)
        )

        GithubProvider._check(report, "ada")

        self.assertEqual(report.problems, [])

    def test_without_the_app_page_the_message_still_says_where_to_look(self):
        text = problem("acme", [("checks", "read")], None)

        self.assertIn("Checks (read)", text)
        self.assertIn("Permissions & events", text)

    def test_missing_compares_levels(self):
        self.assertEqual(
            missing(
                {"issues": "read", "checks": "write"},
                {"issues": "write", "checks": "read"},
            ),
            [("issues", "write")],
        )

    def test_a_refused_call_carries_the_settings_page(self):
        from action_platform.core.rest import PermissionMissing

        error = PermissionMissing(
            "POST x → 403: Resource not accessible by integration. The GitHub App lacks the Issues (write) permission.",
            "issues",
            "write",
        )

        with mock.patch(
            "app.services.integrations.hosts.github_permissions.permissions_url",
            return_value=URL,
        ):
            text = explain(error, "action-platform-stackin")

        self.assertIn("Issues (write)", text)
        self.assertIn(URL, text)
        self.assertIn("must accept", text)

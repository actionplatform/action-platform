"""The access report's installation rows: avatar, links, status and the selected total."""

import unittest
from datetime import UTC, datetime

from app.services.integrations.hosts.access import InstallationStatus
from app.services.integrations.hosts.github import (
    HANDLED,
    GithubProvider,
    installation_status,
)

API = "https://api.github.com"
WRITE = dict.fromkeys(HANDLED, "write")


class FakeProbe:
    def __init__(self, repositories: dict | None = None) -> None:
        self.repositories = repositories
        self.urls: list[str] = []

    def get(self, url: str) -> tuple[int, dict | None]:
        self.urls.append(url)

        return 200, self.repositories


def item(**overrides) -> dict:
    base = {
        "id": 42,
        "account": {
            "login": "acme",
            "type": "Organization",
            "avatar_url": "https://avatars.githubusercontent.com/u/1?v=4",
            "html_url": "https://github.com/acme",
        },
        "target_type": "Organization",
        "repository_selection": "all",
        "permissions": dict(WRITE),
        "suspended_at": None,
    }
    base.update(overrides)

    return base


class InstallationRowTest(unittest.TestCase):
    def row(self, probe: FakeProbe | None = None, **overrides):
        return GithubProvider()._installation(
            API, probe or FakeProbe(), item(**overrides)
        )

    def test_all_repositories_reads_avatar_links_and_id(self):
        owner = self.row()

        self.assertEqual(owner.status, InstallationStatus.INSTALLED_ALL)
        self.assertEqual(owner.installation_id, "42")
        self.assertEqual(
            owner.avatar_url, "https://avatars.githubusercontent.com/u/1?v=4"
        )
        self.assertEqual(owner.html_url, "https://github.com/acme")
        self.assertEqual(owner.target_type, "Organization")
        self.assertEqual(owner.kind, "org")
        self.assertIsNone(owner.selected_total)
        self.assertEqual(owner.as_dict()["avatar"], owner.avatar_url)
        self.assertEqual(owner.as_dict()["status"], "installed_all")

    def test_selected_repositories_keep_the_total_beyond_the_first_page(self):
        probe = FakeProbe(
            {
                "total_count": 240,
                "repositories": [{"full_name": f"acme/r{n}"} for n in range(100)],
            }
        )

        owner = self.row(probe, repository_selection="selected")

        self.assertEqual(owner.status, InstallationStatus.INSTALLED_SELECTED)
        self.assertEqual(len(owner.selected or []), 100)
        self.assertEqual(owner.selected_total, 240)
        self.assertEqual(owner.as_dict()["selectedTotal"], 240)

    def test_missing_handled_permission_is_pending(self):
        owner = self.row(permissions={**WRITE, "administration": "read"})

        self.assertEqual(owner.status, InstallationStatus.PERMISSIONS_PENDING)

    def test_suspended_wins_over_pending_permissions(self):
        owner = self.row(
            suspended_at="2026-12-01T10:00:00Z",
            permissions={**WRITE, "contents": "read"},
        )

        self.assertEqual(owner.status, InstallationStatus.SUSPENDED)
        self.assertEqual(owner.suspended_at, datetime(2026, 12, 1, 10, tzinfo=UTC))
        self.assertEqual(owner.as_dict()["suspendedAt"], "2026-12-01T10:00:00+00:00")

    def test_user_installation_does_not_need_members(self):
        permissions = {k: v for k, v in WRITE.items() if k != "members"}
        owner = self.row(
            account={"login": "ada", "type": "User"},
            target_type="User",
            permissions=permissions,
        )

        self.assertEqual(owner.kind, "user")
        self.assertEqual(owner.status, InstallationStatus.INSTALLED_ALL)
        self.assertEqual(
            owner.configure_url, "https://github.com/settings/installations/42"
        )
        self.assertIsNone(owner.avatar_url)

    def test_account_type_is_the_fallback_without_target_type(self):
        overrides = item()
        del overrides["target_type"]

        owner = GithubProvider()._installation(API, FakeProbe(), overrides)

        self.assertEqual(owner.kind, "org")
        self.assertEqual(owner.target_type, "Organization")

    def test_no_installation_is_created(self):
        self.assertEqual(installation_status(None), InstallationStatus.CREATED)


if __name__ == "__main__":
    unittest.main()

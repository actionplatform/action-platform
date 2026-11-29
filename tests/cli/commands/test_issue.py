"""action_platform.cli.commands.issue — an issue opened through the hosted platform prints the number a branch takes."""

from __future__ import annotations

from rich.console import Console

from action_platform.cli.commands import issue
from action_platform.remote import client
from tests.support import TempCase

PROJECTS = [
    {
        "id": "p1",
        "name": "Shop",
        "slug": "shop",
        "apps": [{"id": "d1", "name": "orders", "registry_id": "r1"}],
    }
]


class IssueCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.calls: list[tuple[str, str, object]] = []
        self.console = Console(record=True, width=200)
        self.patch(issue, "console", self.console)
        self.patch(
            client.Remote,
            "from_credentials",
            classmethod(lambda cls, server=None: cls("https://p.example", "tok")),
        )

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append((method, url, body))

            if url.split("?")[0].endswith("/projects"):
                return PROJECTS

            return {"number": 42, "url": "https://x/issues/42"}

        self.patch(client, "_request", fake_request)

    def test_the_issue_goes_to_the_app_and_its_number_is_printed(self):
        issue.run(
            title="fix(deps): bump axios",
            body="CVE-1",
            label=["security"],
            app="orders",
        )

        method, url, body = self.calls[-1]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/projects/-/apps/r1/issues"))
        self.assertEqual(
            body,
            {"title": "fix(deps): bump axios", "body": "CVE-1", "labels": ["security"]},
        )
        self.assertIn("opened #42 https://x/issues/42", self.console.export_text())

"""action_platform.cli.commands.merge — a merge goes through the hosted platform: dry run first, the gates printed, --merge merges."""

from __future__ import annotations

from rich.console import Console

from action_platform.cli.commands import merge
from action_platform.core.exception import ActionPlatformError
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
PLAN = {
    "number": 7,
    "url": "https://x/pr/7",
    "head": "feature/7-x",
    "base": "develop",
    "sha": "0123456789abcdef",
    "method": "squash",
    "problems": [],
    "ok": True,
    "dry_run": True,
    "merged": False,
}


class MergeCommandTest(TempCase):
    def setUp(self):
        super().setUp()
        self.calls: list[tuple[str, str, object]] = []
        self.answer: dict = dict(PLAN)
        self.held = False
        self.console = Console(record=True, width=200)
        self.patch(merge, "console", self.console)
        self.patch(
            client.Remote,
            "from_credentials",
            classmethod(lambda cls, server=None: cls("https://p.example", "tok")),
        )

        def fake_request(method, url, body=None, token=None, **kwargs):
            self.calls.append((method, url, body))

            if url.split("?")[0].endswith("/projects"):
                return PROJECTS

            if url.endswith("/jobs/j1"):
                return {
                    "id": "j1",
                    "kind": "merge",
                    "status": "done",
                    "result": {
                        **PLAN,
                        "dry_run": False,
                        "merged": True,
                        "merge_sha": "m1",
                    },
                }

            if body and body.get("dry_run") is False and self.held:
                return {
                    "job": "j1",
                    "poll": "/api/v1/jobs/j1",
                    "status": "queued",
                    "approval": "a1",
                    "message": "waiting for approval: a1",
                }

            if body and body.get("dry_run") is False:
                return {"job": "j1", "poll": "/api/v1/jobs/j1", "status": "queued"}

            return self.answer

        self.patch(client, "_request", fake_request)
        self.patch(client.time, "sleep", lambda s: None)

    def test_a_dry_run_prints_the_method_and_merges_nothing(self):
        merge.run(number=7, app="orders", dry_run=True, yes=False)

        _, url, body = self.calls[-1]
        self.assertTrue(url.endswith("/projects/-/apps/r1/merge"))
        self.assertEqual(body, {"number": 7, "dry_run": True})
        out = self.console.export_text()
        self.assertIn("feature/7-x → develop by squash at 0123456789ab", out)
        self.assertIn("run again with --merge", out)

    def test_notes_are_printed_with_the_plan(self):
        self.answer = {**PLAN, "notes": ["CI is not configured for this app"]}

        merge.run(number=7, app="orders", dry_run=True, yes=False)

        self.assertIn("CI is not configured for this app", self.console.export_text())

    def test_problems_are_listed_and_the_command_fails(self):
        self.answer = {**PLAN, "ok": False, "problems": ["CI failed on abc"]}

        with self.assertRaisesRegex(ActionPlatformError, "#7 cannot be merged"):
            merge.run(number=7, app="orders", dry_run=True, yes=False)

        self.assertIn("CI failed on abc", self.console.export_text())

    def test_merge_follows_the_job_to_the_merge_commit(self):
        merge.run(number=7, app="orders", dry_run=False, yes=False)

        self.assertIn("merged m1", self.console.export_text())

    def test_yes_checks_the_gates_then_merges_in_one_call(self):
        merge.run(number=7, app="orders", dry_run=True, yes=True)

        merges = [
            body
            for _, url, body in self.calls
            if url.endswith("/projects/-/apps/r1/merge")
        ]
        self.assertEqual(
            merges,
            [{"number": 7, "dry_run": True}, {"number": 7, "dry_run": False}],
        )
        out = self.console.export_text()
        self.assertIn("merged m1", out)
        self.assertNotIn("run again with --merge", out)

    def test_yes_does_not_merge_a_blocked_pull_request(self):
        self.answer = {**PLAN, "ok": False, "problems": ["CI failed on abc"]}

        with self.assertRaisesRegex(ActionPlatformError, "#7 cannot be merged"):
            merge.run(number=7, app="orders", dry_run=True, yes=True)

        bodies = [body for _, url, body in self.calls if url.endswith("/merge")]
        self.assertEqual(bodies, [{"number": 7, "dry_run": True}])
        self.assertIn("CI failed on abc", self.console.export_text())

    def test_yes_leaves_a_held_merge_unmerged(self):
        self.held = True

        merge.run(number=7, app="orders", dry_run=True, yes=True)

        out = self.console.export_text()
        self.assertIn("waiting for approval: a1", out)
        self.assertNotIn("merged m1", out)

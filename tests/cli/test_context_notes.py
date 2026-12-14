"""`action-platform context <verb>`: the app's or the project's entries on the platform, through the client."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from typer.testing import CliRunner

from action_platform.cli.commands import notes
from action_platform.cli.setup import app
from action_platform.remote.client import Remote
from action_platform.remote.schemas import AppRef, ProjectRow

PROJECT = ProjectRow.model_validate({"id": "p1", "name": "Web", "slug": "web"})
APP = AppRef.model_validate({"id": "a1", "registry_id": "r1", "name": "demo"})
ENTRY = {
    "id": "e1",
    "app_id": "a1",
    "title": "Deploy notes",
    "body": "Run the migrations first.",
    "tags": ["ops"],
    "created_at": "2026-12-01T10:00:00Z",
    "updated_at": "2026-12-01T10:00:00Z",
}


class ContextCommandsTest(unittest.TestCase):
    def setUp(self):
        self.sent: list[tuple] = []
        self.remote = Remote("https://p.example", "t")

        def call(method, path, body=None, organization=None, **query):
            self.sent.append((method, path, body, query))

            if method == "DELETE":
                return None

            if path.endswith("/context"):
                return (
                    {"items": [ENTRY], "can_write": True, "can_delete": True}
                    if method == "GET"
                    else ENTRY
                )

            return ENTRY

        patches = (
            mock.patch.object(self.remote, "_call", side_effect=call),
            mock.patch.object(self.remote, "projects", return_value=[PROJECT]),
            mock.patch.object(
                notes.deploy_cmd,
                "_remote_app",
                return_value=(self.remote, PROJECT, APP),
            ),
            mock.patch.object(Remote, "from_credentials", return_value=self.remote),
        )

        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *args: str):
        result = CliRunner().invoke(app, ["context", *args])
        self.assertEqual(result.exit_code, 0, result.output)

        return result.output

    def test_list_reads_the_app_entries(self):
        out = self.run_cli("list", "--tag", "ops")

        self.assertIn("Deploy notes", out)
        self.assertEqual(
            self.sent, [("GET", "projects/p1/apps/a1/context", None, {"tag": "ops"})]
        )

    def test_search_with_a_project_reads_its_own_entries(self):
        out = self.run_cli("search", "deploy", "--project", "web", "--json")

        self.assertEqual(json.loads(out)["items"][0]["id"], "e1")
        self.assertEqual(
            self.sent, [("GET", "projects/p1/context", None, {"q": "deploy"})]
        )

    def test_create_and_update_send_the_entry(self):
        self.run_cli(
            "create", "--title", "T", "--body", "b", "--tag", "ops", "--tag", "db"
        )
        self.run_cli("update", "e1", "--title", "New")

        self.assertEqual(
            self.sent,
            [
                (
                    "POST",
                    "projects/p1/apps/a1/context",
                    {"title": "T", "body": "b", "tags": ["ops", "db"]},
                    {},
                ),
                ("PATCH", "projects/p1/apps/a1/context/e1", {"title": "New"}, {}),
            ],
        )

    def test_the_old_verbs_still_run(self):
        self.run_cli("add", "--title", "T")
        self.run_cli("edit", "e1", "--title", "New")
        self.run_cli("remove", "e1", "--yes")

        self.assertEqual(
            [sent[0] for sent in self.sent if sent[0] != "GET"],
            ["POST", "PATCH", "DELETE"],
        )

    def test_get_prints_the_body(self):
        self.assertIn("Run the migrations first.", self.run_cli("get", "e1"))

    def test_delete_is_a_dry_run_without_yes(self):
        out = self.run_cli("delete", "e1")

        self.assertIn("dry run", out)
        self.assertEqual([s[0] for s in self.sent], ["GET"])

        self.run_cli("delete", "e1", "--yes")

        self.assertEqual(
            self.sent[-1][:2], ("DELETE", "projects/p1/apps/a1/context/e1")
        )

    def test_proposals_save_and_discard(self):
        self.run_cli("save", "e1", "--title", "Kept")
        self.run_cli("discard", "e2")

        self.assertEqual(
            self.sent,
            [
                (
                    "POST",
                    "projects/p1/apps/a1/context/proposals/e1/save",
                    {"title": "Kept"},
                    {},
                ),
                ("DELETE", "projects/p1/apps/a1/context/proposals/e2", None, {}),
            ],
        )

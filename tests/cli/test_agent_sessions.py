"""`action-platform agent-sessions <verb>`: the app's agent sessions on the platform, through the client."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from typer.testing import CliRunner

from action_platform.cli.commands import agent_hook, agents
from action_platform.cli.setup import app
from action_platform.remote.client import Remote
from action_platform.remote.schemas import AppRef, ProjectRow

PROJECT = ProjectRow.model_validate({"id": "p1", "name": "Web", "slug": "web"})
APP = AppRef.model_validate({"id": "a1", "registry_id": "r1", "name": "demo"})
BASE = "projects/p1/apps/a1/agent-sessions"
SETTINGS = "projects/p1/agent-sessions/settings"
SESSION = {
    "id": "s1",
    "project_id": "p1",
    "app_id": "a1",
    "actor_name": "Ana",
    "provider": "claude-code",
    "branch": "feature/7-x",
    "title": "Login with passkeys",
    "status": "running",
    "created_at": "2026-12-01T10:00:00Z",
    "updated_at": "2026-12-01T10:00:00Z",
}


class AgentSessionsCommandsTest(unittest.TestCase):
    def setUp(self):
        self.sent: list[tuple] = []
        self.remote = Remote("https://p.example", "t")

        def call(method, path, body=None, organization=None, **query):
            self.sent.append((method, path, body, query))

            if path == "projects/p1/agent-sessions/settings":
                return {"visibility": "project", **(body or {})}

            if method == "GET" and path == BASE:
                return {"items": [SESSION], "can_write": True}

            if path.endswith("/events"):
                return {
                    "id": "e1",
                    "session_id": "s1",
                    "created_at": SESSION["created_at"],
                    **(body or {}),
                }

            return {**SESSION, **(body or {})}

        patches = (
            mock.patch.object(self.remote, "_call", side_effect=call),
            mock.patch.object(
                agents.deploy_cmd,
                "_remote_app",
                return_value=(self.remote, PROJECT, APP),
            ),
        )

        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *args: str, code: int = 0):
        result = CliRunner().invoke(app, ["agent-sessions", *args])
        self.assertEqual(result.exit_code, code, result.output)

        return result.output

    def test_list_filters_by_status(self):
        out = self.run_cli("list", "--status", "open")

        self.assertIn("Login with passkeys", out)
        self.assertEqual(self.sent, [("GET", BASE, None, {"status": "open"})])

    def test_create_opens_a_session(self):
        self.run_cli(
            "create", "--provider", "codex", "--title", "T", "--branch", "feature/7-x"
        )

        self.assertEqual(
            self.sent,
            [
                (
                    "POST",
                    BASE,
                    {"provider": "codex", "title": "T", "branch": "feature/7-x"},
                    {},
                )
            ],
        )

    def test_update_and_close(self):
        self.run_cli("update", "s1", "--status", "waiting")
        out = self.run_cli("close", "s1", "--summary", "Use v2", "--status", "done")

        self.assertIn("Use v2", out)
        self.assertEqual(
            self.sent,
            [
                ("PATCH", f"{BASE}/s1", {"status": "waiting"}, {}),
                (
                    "POST",
                    f"{BASE}/s1/close",
                    {"status": "done", "summary": "Use v2"},
                    {},
                ),
            ],
        )

    def test_visibility_reads_and_sets_the_projects_setting(self):
        read = self.run_cli("visibility")
        self.run_cli("visibility", "--set", "owner")

        self.assertIn("project", read)
        self.assertEqual(
            self.sent,
            [
                ("GET", SETTINGS, None, {}),
                ("PUT", SETTINGS, {"visibility": "owner"}, {}),
            ],
        )

    def test_visibility_refuses_an_unknown_value(self):
        self.run_cli("visibility", "--set", "nobody", code=1)

        self.assertEqual(self.sent, [])

    def test_an_update_with_nothing_to_change_fails(self):
        self.run_cli("update", "s1", code=1)

        self.assertEqual(self.sent, [])

    def test_record_and_events(self):
        self.run_cli(
            "record",
            "s1",
            "--kind",
            "test_result",
            "--title",
            "pytest",
            "--status",
            "passed",
        )

        self.assertEqual(
            self.sent,
            [
                (
                    "POST",
                    f"{BASE}/s1/events",
                    {"kind": "test_result", "title": "pytest", "status": "passed"},
                    {},
                )
            ],
        )


class SessionOptionTest(unittest.TestCase):
    def test_issue_carries_the_session_from_the_environment(self):
        remote = mock.Mock()
        remote.create_issue.return_value = mock.Mock(number=7, url="u")

        with mock.patch(
            "action_platform.cli.commands.issue._remote_app",
            return_value=(remote, PROJECT, APP),
        ):
            result = CliRunner().invoke(
                app, ["branches", "issue", "T"], env={"AP_SESSION_ID": "s1"}
            )

        self.assertEqual(result.exit_code, 0, result.output)
        remote.create_issue.assert_called_once_with("r1", "T", "", [], session_id="s1")


class AgentHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.sent: list[tuple] = []
        self.remote = Remote("https://p.example", "t")

        def call(method, path, body=None, organization=None, **query):
            self.sent.append((method, path, body))

            return {**SESSION, **(body or {})}

        for patch in (
            mock.patch.object(self.remote, "_call", side_effect=call),
            mock.patch.object(
                agents.deploy_cmd,
                "_remote_app",
                return_value=(self.remote, PROJECT, APP),
            ),
            mock.patch.object(agent_hook, "STATE", self.tmp / "state"),
            mock.patch.object(agent_hook, "_branch", return_value="feature/2311-auto"),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def hook(self, verb: str, payload: dict, *args: str):
        result = CliRunner().invoke(
            app,
            ["agent-sessions", "hook", verb, *args],
            input=json.dumps(payload),
        )
        self.assertEqual(result.exit_code, 0, result.output)

    def test_start_opens_a_session_from_the_branch_and_stop_closes_it(self):
        payload = {"session_id": "abc", "cwd": str(self.tmp), "model": "opus"}

        self.hook("start", payload)
        self.hook("stop", payload)

        self.assertEqual(
            self.sent,
            [
                (
                    "POST",
                    BASE,
                    {
                        "provider": "claude-code",
                        "title": "#2311 feature/2311-auto",
                        "model": "opus",
                        "issue": "2311",
                        "branch": "feature/2311-auto",
                    },
                ),
                ("POST", f"{BASE}/s1/close", {"status": "done"}),
            ],
        )

    def test_stop_closes_the_session_after_its_directory_is_gone(self):
        gone = self.tmp / "gone"
        gone.mkdir()
        payload = {"session_id": "abc", "cwd": str(gone)}

        self.hook("start", payload)
        gone.rmdir()
        self.hook("stop", payload)

        self.assertEqual(
            self.sent[-1], ("POST", f"{BASE}/s1/close", {"status": "done"})
        )

    def test_a_second_start_of_the_same_run_opens_nothing(self):
        payload = {"session_id": "abc", "cwd": str(self.tmp)}

        self.hook("start", payload)
        self.hook("start", payload)

        self.assertEqual(len(self.sent), 1)

    def test_stop_without_a_start_does_nothing(self):
        self.hook("stop", {"session_id": "abc", "cwd": str(self.tmp)})

        self.assertEqual(self.sent, [])

    def test_a_failing_platform_never_fails_the_hook(self):
        with mock.patch.object(self.remote, "_call", side_effect=RuntimeError("down")):
            self.hook("start", {"session_id": "abc", "cwd": str(self.tmp)})
            self.hook("stop", {"session_id": "abc", "cwd": str(self.tmp)})

    def test_an_empty_payload_does_nothing(self):
        self.hook("start", {})

        self.assertEqual(self.sent, [])

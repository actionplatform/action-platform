"""action_platform.mcp.tools.lifecycle deploy, rollback and release on a checkout linked to a hosted platform: the platform runs them and applies its freezes and approval policies; an unlinked checkout runs them here."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace

from action_platform.core.context import DeployResult
from action_platform.core.exception import ActionPlatformError
from action_platform.mcp.tools import lifecycle
from tests.mcp.support import HAS_MCP
from tests.remote.fake_platform import SERVER, PlatformCase


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class GovernedToolsTest(PlatformCase):
    def setUp(self) -> None:
        super().setUp()
        from action_platform.mcp import build

        self.server = build()
        tool = SimpleNamespace(
            deploy=self.local_deploy,
            rollback=lambda **kwargs: self.local.append("rollback"),
            release=self.local_release,
        )
        self.patch(lifecycle, "_tool", lambda project: tool)

    def local_deploy(self, **kwargs):
        self.local.append("deploy")

        return [DeployResult(target="web", ok=True, version="1.3.0")]

    def local_release(self, **kwargs):
        self.local.append("release")

        return SimpleNamespace(
            current_version="1.3.0",
            next_version="1.3.1",
            changelog="",
            steps=[],
            pull_request=None,
            warnings=[],
        )

    def call(self, name: str, **kwargs):
        from mcp.server.mcpserver.exceptions import ToolError

        try:
            result = asyncio.run(
                self.server.call_tool(name, {"project": str(self.repo), **kwargs})
            )
        except ToolError as e:
            return {"error": str(e)}

        return result.structured_content.get("result", result.structured_content)

    def test_not_logged_in_deploys_here(self):
        self.call("deploy", dry_run=False)

        self.assertEqual(self.local, ["deploy"])
        self.assertEqual(self.calls, [])

    def test_logged_in_with_no_matching_app_deploys_here(self):
        self.login()
        self.apps = []

        self.call("deploy", dry_run=False)

        self.assertEqual(self.local, ["deploy"])

    def test_an_app_the_token_does_not_reach_refuses_and_runs_nothing_here(self):
        self.login()
        self.apps = []
        self.known = {"known": True}

        for name in ("deploy", "rollback", "release"):
            with self.subTest(tool=name):
                answer = self.call(name, dry_run=False)

                self.assertIn("token", answer["error"])

        self.assertEqual(self.local, [])

    def test_a_linked_deploy_runs_on_the_platform(self):
        self.login()

        answer = self.call("deploy", stage="prod", dry_run=False, version="1.3.0")

        self.assertEqual(self.local, [])
        self.assertEqual(answer[0]["url"], "https://w")
        self.assertFalse(self.sent("/projects/-/apps/r1/deploy")[0]["dry_run"])

    def test_a_linked_dry_run_is_the_platforms_dry_run(self):
        self.login()

        self.call("deploy", stage="prod")

        self.assertTrue(self.sent("/deploy")[0]["dry_run"])
        self.assertEqual(self.local, [])

    def test_a_frozen_scope_refuses(self):
        self.login()
        self.mode = "frozen"

        answer = self.call("deploy", stage="prod", dry_run=False)

        self.assertIn("frozen", answer["error"])
        self.assertEqual(self.local, [])

    def test_a_hotfix_with_a_reason_waits_for_approval(self):
        self.login()
        self.mode = "frozen"

        answer = self.call(
            "deploy", stage="prod", dry_run=False, version="1.3.1", reason="down"
        )

        self.assertEqual(self.sent("/deploy")[0]["reason"], "down")
        self.assertEqual(answer["approval"], "a1")
        self.assertEqual(answer["message"], "waiting for approval: a1")
        self.assertEqual(self.local, [])

    def test_an_approval_policy_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        answer = self.call("deploy", stage="prod", dry_run=False)

        self.assertEqual(answer["message"], "waiting for approval: a1")
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses(self):
        self.login()
        self.apps = ActionPlatformError(f"cannot reach {SERVER}: refused")

        answer = self.call("deploy", stage="prod", dry_run=False)

        self.assertIn(SERVER, answer["error"])
        self.assertEqual(self.local, [])

    def test_not_logged_in_rolls_back_here(self):
        self.call("rollback", to_version="1.2.0")

        self.assertEqual(self.local, ["rollback"])

    def test_a_linked_rollback_runs_on_the_platform(self):
        self.login()
        self.mode = "approval"

        answer = self.call(
            "rollback", target="web", stage="prod", reason="broken checkout"
        )

        body = self.sent("/deploy")[0]
        self.assertEqual(body["version"], "v1.2.0")
        self.assertEqual(body["reason"], "broken checkout")
        self.assertEqual(answer["approval"], "a1")
        self.assertEqual(self.local, [])

    def test_a_frozen_scope_refuses_the_rollback(self):
        self.login()
        self.mode = "frozen"

        answer = self.call("rollback", to_version="1.2.0", target="web", stage="prod")

        self.assertIn("frozen", answer["error"])
        self.assertEqual(self.local, [])

    def test_not_logged_in_releases_here(self):
        self.call("release")

        self.assertEqual(self.local, ["release"])

    def test_a_linked_release_dry_run_is_the_platforms(self):
        self.login()

        answer = self.call("release", level="minor")

        self.assertEqual(answer["next"], "1.4.0")
        self.assertEqual(self.sent("/release")[0]["branch"], "main")
        self.assertEqual(self.local, [])

    def test_a_held_release_waits_for_approval(self):
        self.login()
        self.mode = "approval"

        answer = self.call("release", dry_run=False)

        self.assertEqual(answer["message"], "waiting for approval: a1")
        self.assertEqual(self.local, [])

    def test_an_unreachable_platform_refuses_the_release(self):
        self.login()
        self.mode = "down"

        answer = self.call("release", dry_run=False)

        self.assertIn(SERVER, answer["error"])
        self.assertEqual(self.local, [])

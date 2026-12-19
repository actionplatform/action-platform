"""A tool that changes something or previews a change names the tools that usually follow it, and a refusal names the permission it lacks."""

import asyncio
import unittest

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote, RemoteError
from tests.mcp.support import HAS_MCP
from tests.mcp.tools.test_remote import FakeRemote

if HAS_MCP:
    from mcp.client import Client

    from action_platform.mcp import catalog, guidance, next_steps, server
    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools import remote as remote_tools

WITHOUT_PERMISSION = {"feedback_send", "organizations_leave", "deployments_decide"}


class Refusing(FakeRemote):
    def start_branch(self, *args, **kwargs):
        raise RemoteError(403, "forbidden")


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class NextStepsTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))
        self.servers = {"local": server.build(None), "remote": server.build("")}

    def tearDown(self):
        Remote.from_credentials = self.original

    def available(self, mcp) -> dict:
        return {
            t.name: t
            for t in catalog.registered(mcp)
            if not catalog.deprecated(t.description)
        }

    def test_every_tool_that_changes_something_or_previews_names_what_follows(self):
        for label, mcp in self.servers.items():
            available = self.available(mcp)

            for name, tool in available.items():
                if not next_steps.follows(name, tool):
                    continue

                with self.subTest(server=label, tool=name):
                    steps = next_steps.steps_for(name, tool, {}, available)

                    self.assertTrue(steps)

                    for step in steps:
                        self.assertIn(step["tool"], available)
                        self.assertTrue(step["reason"])

    def test_a_read_names_no_next_steps(self):
        available = self.available(self.servers["remote"])

        self.assertEqual(
            next_steps.steps_for(
                "scopes_list", available["scopes_list"], {}, available
            ),
            [],
        )

    def test_a_dry_run_says_to_call_again_and_a_real_run_does_not(self):
        available = self.available(self.servers["remote"])
        tool = available["releases_create"]
        dry = next_steps.steps_for("releases_create", tool, {}, available)
        real = next_steps.steps_for(
            "releases_create", tool, {"dry_run": False}, available
        )

        self.assertEqual(dry[0]["tool"], "releases_create")
        self.assertNotIn("releases_create", [s["tool"] for s in real])
        self.assertEqual(real[0]["tool"], "releases_readiness")

    def test_the_flows_of_the_catalog_drive_the_next_steps(self):
        available = self.available(self.servers["remote"])

        steps = next_steps.steps_for(
            "branches_commit", available["branches_commit"], {}, available
        )

        self.assertEqual(steps[0]["tool"], "pull_requests_propose")
        self.assertIn("ship a change", steps[0]["reason"])

    def test_opening_a_session_leads_to_the_branch(self):
        available = self.available(self.servers["remote"])

        steps = next_steps.steps_for(
            "agent_sessions_create", available["agent_sessions_create"], {}, available
        )

        self.assertEqual(steps[0]["tool"], "branches_start")

    def test_the_instructions_say_how_a_session_is_recorded(self):
        text = self.servers["remote"].instructions

        for needle in ("hooks", "agent_sessions_create", "agent_sessions_close"):
            self.assertIn(needle, text)

    def test_the_session_tools_say_when_to_call_them(self):
        available = self.available(self.servers["remote"])

        self.assertIn("no hook", available["agent_sessions_create"].description)
        self.assertIn("hook", available["agent_sessions_close"].description)

    def test_every_extra_step_names_a_tool_a_server_serves(self):
        served = {n for mcp in self.servers.values() for n in self.available(mcp)}

        for own, steps in next_steps.EXTRA.items():
            with self.subTest(tool=own):
                self.assertIn(own, served)

                for name, reason in steps:
                    self.assertIn(name, served)
                    self.assertTrue(reason)

    def test_the_answer_carries_next_steps_in_its_structure_and_its_text(self):
        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, FakeRemote())
        catalog.register(mcp, FakeRemote())
        mcp.middleware.append(next_steps.middleware(mcp))

        async def run():
            async with Client(mcp) as client:
                return (
                    await client.call_tool("scopes_list", {"id": "a1"}),
                    await client.call_tool(
                        "releases_create", {"id": "a1", "dry_run": True}
                    ),
                )

        read, write = asyncio.run(run())

        self.assertNotIn("next_steps", read.structured_content or {})
        self.assertEqual(
            write.structured_content["next_steps"][0]["tool"], "releases_create"
        )
        self.assertTrue(
            write.content[-1].text.startswith("Next steps: releases_create")
        )


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class RefusalTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))
        self.tools = {
            t.name: t
            for t in catalog.registered(server.build(""))
            if not catalog.deprecated(t.description)
        }

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_a_refusal_names_the_permission_the_tool_needs(self):
        error = RemoteError(403, "forbidden")

        for name, tool in self.tools.items():
            for permission in guidance.needed(tool.description):
                with self.subTest(tool=name, permission=permission):
                    message = guidance.refusal(error, tool.description)

                    self.assertIn(permission, message)
                    self.assertIn("organizations_whoami", message)

    def test_every_remote_tool_that_writes_names_a_permission_or_says_why_not(self):
        for name, tool in self.tools.items():
            if not next_steps.writes(tool) or name in WITHOUT_PERMISSION:
                continue

            with self.subTest(tool=name):
                self.assertTrue(
                    guidance.needed(tool.description),
                    "its description names no permission: add `Needs <permission>.`",
                )

    def test_a_refusal_without_a_named_permission_still_names_the_role_and_scope(self):
        message = guidance.refusal(
            RemoteError(403, "forbidden"), "Leave the organization."
        )

        self.assertIn("a role or a token scope", message)
        self.assertIn("organizations_whoami", message)

    def test_a_refusal_that_already_names_it_is_not_repeated(self):
        message = guidance.refusal(
            RemoteError(403, "needs app.release"), "Ship it. Needs app.release."
        )

        self.assertEqual(message.count("app.release"), 1)

    def test_an_expired_token_says_how_to_log_in_again(self):
        message = guidance.refusal(RemoteError(401, "unauthorized"), "Ship it.")

        self.assertIn("action-platform login", message)

    def test_another_error_is_left_as_it_is(self):
        self.assertFalse(guidance.refused(RemoteError(404, "no app")))
        self.assertFalse(guidance.refused(ActionPlatformError("no scope")))

    def test_the_tool_error_carries_the_missing_permission(self):
        mcp = MCPServer("action-platform")
        remote_tools.register(mcp, Refusing())

        with self.assertRaises(Exception) as caught:
            asyncio.run(
                mcp.call_tool(
                    "branches_start", {"id": "a1", "kind": "feature", "code": "1"}
                )
            )

        self.assertIn("app.flow", str(caught.exception))
        self.assertIn("organizations_whoami", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

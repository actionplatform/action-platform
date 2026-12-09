from __future__ import annotations

import asyncio
import unittest

from action_platform import __version__
from action_platform.core.exception import ActionPlatformError
from action_platform.mcp.tools.remote.since import (
    SINCE,
    UPGRADE,
    needed,
    older,
    outdated,
    version_key,
)
from action_platform.remote.schemas import Me

try:
    from mcp.client import Client

    from action_platform.mcp.server import MCPServer, _check_the_version

    HAS_MCP = True
except ImportError:
    HAS_MCP = False


class VersionTest(unittest.TestCase):
    def test_versions_order_by_number(self):
        self.assertTrue(older("0.47.0", "0.49.0"))
        self.assertTrue(older("0.9.0", "0.10.0"))
        self.assertTrue(older("0.50.0-rc.1", "0.50.1"))
        self.assertFalse(older("0.49.0", "0.49.0"))
        self.assertFalse(older("1.0.0", "0.49.0"))
        self.assertEqual(version_key("v1.2"), (1, 2, 0))

    def test_no_minimum_is_never_older(self):
        self.assertFalse(older("0.1.0", None))
        self.assertFalse(older("0.1.0", ""))
        self.assertIsNone(outdated(None))

    def test_an_older_client_is_told_how_to_upgrade(self):
        notice = outdated("0.49.0", "0.47.0")

        self.assertIn("runs 0.47.0", notice)
        self.assertIn("from 0.49.0 on", notice)
        self.assertIn(UPGRADE, notice)
        self.assertIn("uvx --refresh", notice)
        self.assertIn("pip install -U", notice)
        self.assertIsNone(outdated("0.49.0", "0.49.0"))

    def test_needed_is_the_newest_release_among_the_tools(self):
        self.assertEqual(needed(["whoami", "create_issue"]), SINCE["create_issue"])
        self.assertEqual(needed([]), "0.0.0")

    def test_every_entry_is_a_release_no_later_than_the_next_one(self):
        major, minor, _ = version_key(__version__)

        for tool, version in SINCE.items():
            with self.subTest(tool=tool):
                self.assertRegex(version, r"^\d+\.\d+\.\d+$")
                self.assertLessEqual(version_key(version), (major, minor + 1, 0))

    def test_the_platform_minimum_reaches_the_client(self):
        self.assertEqual(
            Me.model_validate({"min_client_version": "0.49.0"}).min_client_version,
            "0.49.0",
        )
        self.assertIsNone(Me.model_validate({}).min_client_version)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class CatalogTest(unittest.TestCase):
    def test_every_remote_tool_names_the_release_that_ships_it(self):
        from action_platform.mcp.tools import remote as remote_tools
        from tests.mcp.tools.test_remote import FakeRemote

        server = MCPServer("action-platform")
        remote_tools.register(server, FakeRemote(), admin=True)
        tools = {t.name for t in asyncio.run(server.list_tools())}

        self.assertEqual(set(SINCE), tools)


class Platform:
    def __init__(self, minimum: str | None = None, error: Exception | None = None):
        self.minimum = minimum
        self.error = error
        self.asked = 0

    def whoami(self) -> Me:
        self.asked += 1

        if self.error:
            raise self.error

        return Me(min_client_version=self.minimum)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class FirstCallTest(unittest.TestCase):
    def texts(self, platform: Platform, calls: int = 2) -> list[list[str]]:
        server = MCPServer("action-platform")

        @server.tool()
        def ping() -> str:
            return "pong"

        server.middleware.append(_check_the_version(platform))

        async def run() -> list[list[str]]:
            async with Client(server) as client:
                out = []

                for _ in range(calls):
                    result = await client.call_tool("ping", {})
                    out.append([c.text for c in result.content])

                return out

        return asyncio.run(run())

    def test_an_older_client_hears_it_on_the_first_call_only(self):
        platform = Platform("999.0.0")

        first, second = self.texts(platform)

        self.assertEqual(first[0], "pong")
        self.assertIn("from 999.0.0 on", first[1])
        self.assertIn("uvx --refresh", first[1])
        self.assertEqual(second, ["pong"])
        self.assertEqual(platform.asked, 1)

    def test_a_current_client_hears_nothing(self):
        self.assertEqual(self.texts(Platform(__version__)), [["pong"], ["pong"]])
        self.assertEqual(self.texts(Platform(None)), [["pong"], ["pong"]])

    def test_a_platform_that_cannot_answer_changes_nothing(self):
        platform = Platform(error=ActionPlatformError("offline"))

        self.assertEqual(self.texts(platform), [["pong"], ["pong"]])
        self.assertEqual(platform.asked, 1)


if __name__ == "__main__":
    unittest.main()

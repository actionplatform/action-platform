"""Every tool says what it does and every argument says what it takes."""

from __future__ import annotations

import asyncio
import unittest

from tests.mcp.support import HAS_MCP, McpCase
from tests.mcp.tools.test_remote import FakeRemote

SHORT = 30


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class DescriptionsTest(McpCase):
    def servers(self) -> dict:
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        remote = MCPServer("action-platform")
        remote_tools.register(remote, FakeRemote(), True)

        return {
            "local": self.tools(),
            "remote": {t.name: t for t in asyncio.run(remote.list_tools())},
        }

    def current(self):
        for server, tools in self.servers().items():
            for name, tool in tools.items():
                if not (tool.description or "").startswith("Deprecated:"):
                    yield server, name, tool

    def test_every_tool_has_a_first_line_that_says_something(self):
        for server, name, tool in self.current():
            with self.subTest(server=server, tool=name):
                first = (tool.description or "").strip().split("\n")[0]

                self.assertGreaterEqual(len(first), SHORT)

    def test_every_argument_has_a_description(self):
        for server, name, tool in self.current():
            properties = (tool.input_schema or {}).get("properties", {})

            for argument, schema in properties.items():
                with self.subTest(server=server, tool=name, argument=argument):
                    self.assertTrue(schema.get("description"))


if __name__ == "__main__":
    unittest.main()

"""The resource tools of the local and the remote server follow the one declared catalog."""

from __future__ import annotations

import asyncio
import unittest

from action_platform.core.operations import LEGACY_MCP, OPERATIONS, SPEC
from tests.mcp.support import HAS_MCP, McpCase
from tests.mcp.tools.test_remote import FakeRemote


def resource_of(name: str) -> str | None:
    """The SPEC resource a `<resource>_<verb>` name belongs to, if any."""
    head = name.split("_", 1)[0]

    return head if head in SPEC and "_" in name else None


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class CatalogTest(McpCase):
    def setUp(self):
        super().setUp()
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        remote = MCPServer("action-platform")
        remote_tools.register(remote, FakeRemote())
        self.local_tools = self.tools()
        self.remote_tools = {t.name: t for t in asyncio.run(remote.list_tools())}

    def servers(self) -> dict:
        return {"local": self.local_tools, "remote": self.remote_tools}

    def test_every_resource_tool_is_a_declared_operation(self):
        for server, tools in self.servers().items():
            for name in tools:
                if resource_of(name) is None:
                    continue

                with self.subTest(server=server, tool=name):
                    self.assertIn(name, OPERATIONS)

    def test_every_legacy_name_is_registered_and_deprecated(self):
        for new, olds in LEGACY_MCP.items():
            for old in olds:
                registered = [
                    tools[old] for tools in self.servers().values() if old in tools
                ]

                with self.subTest(tool=old):
                    self.assertTrue(registered)

                    for found in registered:
                        self.assertTrue(found.description.startswith("Deprecated:"))
                        self.assertIn(f"`{new}`", found.description)

    def test_a_tool_on_both_servers_keeps_one_name_and_hint(self):
        both = set(self.local_tools) & set(self.remote_tools)

        for name in sorted(n for n in both if n in OPERATIONS):
            with self.subTest(tool=name):
                local = self.local_tools[name].annotations
                remote = self.remote_tools[name].annotations

                self.assertEqual(local.read_only_hint, remote.read_only_hint)
                self.assertEqual(local.read_only_hint, not OPERATIONS[name].mutating)

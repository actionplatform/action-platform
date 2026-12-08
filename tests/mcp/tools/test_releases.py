"""The releases tools: the new names, the old ones next to them, and one release read by version."""

from __future__ import annotations

import asyncio
import json
import unittest
from typing import Any

from action_platform.core.operations import OPERATIONS
from tests.mcp.support import HAS_MCP
from tests.mcp.tools.test_remote import FakeRemote

if HAS_MCP:
    from mcp.server.mcpserver.exceptions import ToolError

ROWS = [
    {"tag": "v1.4.0", "version": "1.4.0", "date": "2026-12-01", "latest": True},
    {"tag": "web/v2.0.0-rc.1", "version": "2.0.0-rc.1", "prerelease": True},
]


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ReleasesToolsTest(unittest.TestCase):
    def setUp(self):
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        self.fake = FakeRemote()
        self.fake.releases = lambda id: self.found(id)
        self.asked: list[str] = []
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, self.fake)

    def found(self, id: str):
        from action_platform.remote.schemas import ReleaseRow

        self.asked.append(id)

        return [ReleaseRow(**r) for r in ROWS]

    def call(self, tool: str, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool(tool, args))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    def test_every_releases_operation_is_a_remote_tool(self):
        names = {t.name for t in asyncio.run(self.server.list_tools())}
        declared = {n for n, op in OPERATIONS.items() if op.resource == "releases"}

        self.assertEqual(declared - names, set())

    def test_the_old_names_stay_next_to_the_new_ones(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        for old, new in (
            ("release", "releases_create"),
            ("app_releases", "releases_list"),
            ("release_notes", "releases_notes"),
            ("release_readiness", "releases_readiness"),
        ):
            with self.subTest(old=old):
                self.assertTrue(tools[old].description.startswith("Deprecated:"))
                self.assertIn(new, tools[old].description)
                self.assertFalse(tools[new].description.startswith("Deprecated:"))

    def test_list_answers_the_releases_of_the_app(self):
        rows = self.call("releases_list", {"id": "a1"})

        self.assertEqual([r["tag"] for r in rows], ["v1.4.0", "web/v2.0.0-rc.1"])
        self.assertEqual(self.asked, ["a1"])

    def test_get_takes_a_bare_version_or_a_tag(self):
        bare = self.call("releases_get", {"id": "a1", "version": "1.4.0"})
        tag = self.call("releases_get", {"id": "a1", "version": "web/v2.0.0-rc.1"})

        self.assertEqual((bare["tag"], bare["latest"]), ("v1.4.0", True))
        self.assertTrue(tag["prerelease"])

    def test_get_an_unknown_release_says_where_to_look(self):
        with self.assertRaises(ToolError) as caught:
            asyncio.run(
                self.server.call_tool("releases_get", {"id": "a1", "version": "9.9.9"})
            )

        self.assertIn("no release '9.9.9'", str(caught.exception))

    def test_get_is_read_only(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        self.assertTrue(tools["releases_get"].annotations.read_only_hint)
        self.assertTrue(tools["releases_list"].annotations.read_only_hint)
        self.assertTrue(tools["releases_readiness"].annotations.read_only_hint)
        self.assertFalse(tools["releases_create"].annotations.read_only_hint)
        self.assertFalse(tools["releases_notes"].annotations.read_only_hint)

    def test_the_new_tools_that_read_or_cut_do_not_mention_a_job(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        for name in ("create", "list", "get"):
            with self.subTest(tool=name):
                tool = tools[f"releases_{name}"]
                text = json.dumps([tool.description, tool.input_schema]).lower()

                self.assertNotIn("job", text)

    def test_create_and_notes_default_to_a_dry_run(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        for name in ("releases_create", "releases_notes"):
            with self.subTest(tool=name):
                self.assertIs(
                    tools[name].input_schema["properties"]["dry_run"]["default"], True
                )

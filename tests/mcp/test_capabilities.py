"""The capabilities catalog groups every tool, the toolsets filter it, and the glossary and golden tasks stay true."""

from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from tests.mcp.support import HAS_MCP, McpCase
from tests.mcp.tools.test_remote import FakeRemote

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads(
    (Path(__file__).parent / "golden_tasks.json").read_text(encoding="utf-8")
)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class CapabilitiesTest(McpCase):
    def setUp(self):
        super().setUp()
        from action_platform.mcp import catalog
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        self.catalog = catalog
        self.remote = MCPServer("action-platform")
        remote_tools.register(self.remote, FakeRemote())
        catalog.register(self.remote, FakeRemote())

    def remote_tools(self) -> dict:
        return {t.name: t for t in asyncio.run(self.remote.list_tools())}

    def test_every_current_tool_belongs_to_a_domain(self):
        for server, tools in (("local", self.tools()), ("remote", self.remote_tools())):
            for name, tool in tools.items():
                if self.catalog.deprecated(tool.description):
                    continue

                with self.subTest(server=server, tool=name):
                    self.assertIn(
                        self.catalog.domain_of(name),
                        {*self.catalog.DOMAINS, "internal", "plugins"},
                    )

    def test_capabilities_lists_domains_without_deprecated_names(self):
        answer = self.call("capabilities")

        self.assertEqual(answer["server"], "local")
        self.assertIn("release", [d["name"] for d in answer["domains"]])

        for domain in answer["domains"]:
            for tool in domain["tools"]:
                self.assertFalse(tool["deprecated"])

    def test_capabilities_narrows_to_one_domain(self):
        answer = self.call("capabilities", domain="release")

        self.assertEqual([d["name"] for d in answer["domains"]], ["release"])

    def test_capabilities_refuses_an_unknown_domain(self):
        with self.assertRaises(Exception) as caught:
            self.call("capabilities", domain="nope")

        self.assertIn("no domain", str(caught.exception))

    def test_a_tool_that_writes_says_so(self):
        answer = self.call("capabilities", domain="release")
        tools = {t["name"]: t for d in answer["domains"] for t in d["tools"]}

        self.assertTrue(tools["releases_create"]["writes"])

    def test_toolsets_keep_one_domain_and_orientation(self):
        from action_platform.mcp import build

        names = {t.name for t in asyncio.run(build(toolsets=["release"]).list_tools())}

        self.assertIn("releases_create", names)
        self.assertIn("capabilities", names)
        self.assertNotIn("deployments_create", names)

    def test_an_unknown_toolset_names_the_valid_ones(self):
        with self.assertRaises(ActionPlatformError) as caught:
            self.catalog.check_toolsets(["nope"])

        self.assertIn("release", str(caught.exception))

    def test_the_doctor_reports_the_remote_platform(self):
        result = asyncio.run(self.remote.call_tool("mcp_doctor", {}))
        checks = {c["check"]: c for c in result.structured_content["result"]}

        self.assertEqual(checks["version"]["status"], "ok")
        self.assertIn("platform", checks)

    def test_the_doctor_flags_a_ci_host_without_its_runner(self):
        from action_platform.mcp import catalog
        from action_platform.mcp.server import MCPServer
        from action_platform.remote.schemas.ci import CiHostRow

        fake = FakeRemote()
        fake.ci_hosts = lambda: [
            CiHostRow(
                id="c1",
                kind="jenkins",
                name="Jenkins",
                base_url="https://ci.acme.io",
                created_at="2026-12-01T00:00:00Z",
                problem="no CI runner 'jenkins' is installed; install apx-jenkins",
            )
        ]
        server = MCPServer("action-platform")
        catalog.register(server, fake)
        result = asyncio.run(server.call_tool("mcp_doctor", {}))
        checks = {c["check"]: c for c in result.structured_content["result"]}

        self.assertEqual(checks["ci runners"]["status"], "warn")
        self.assertIn("install apx-jenkins", checks["ci runners"]["detail"])

    def test_whats_new_lists_the_newest_version_first(self):
        versions = list(self.catalog.whats_new())

        self.assertEqual(
            versions,
            sorted(versions, key=lambda v: tuple(map(int, v.split("."))), reverse=True),
        )

    def test_the_resources_are_served(self):
        uris = {str(r.uri) for r in asyncio.run(self.server.list_resources())}

        self.assertEqual(
            {u for u in uris if not u.startswith("mcp://docs/")},
            {"mcp://capabilities", "mcp://glossary", "mcp://whats-new"},
        )

    def test_the_glossary_page_matches_the_resource(self):
        from action_platform.mcp import glossary

        page = (ROOT / "docs" / "concept_glossary.md").read_text(encoding="utf-8")

        self.assertEqual(page, glossary.render())

    def test_every_golden_task_names_current_tools_in_its_domain(self):
        tools = {**self.tools(), **self.remote_tools()}

        for case in GOLDEN:
            for name in case["tools"]:
                with self.subTest(task=case["task"], tool=name):
                    self.assertIn(name, tools)
                    self.assertFalse(self.catalog.deprecated(tools[name].description))

                    if case["domain"] != "orient":
                        self.assertEqual(self.catalog.domain_of(name), case["domain"])


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class PermissionsDocTest(McpCase):
    def test_use_mcp_lists_the_permissions_the_tools_name(self):
        from action_platform.mcp import catalog
        from action_platform.mcp.server import MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        remote = MCPServer("action-platform")
        remote_tools.register(remote, FakeRemote(), True)
        page = (ROOT / "docs" / "use_mcp.md").read_text(encoding="utf-8")
        table = catalog.render_permissions(asyncio.run(remote.list_tools()))

        self.assertIn(
            f"<!-- permissions:start -->\n{table}\n<!-- permissions:end -->", page
        )


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class McpMapDocTest(unittest.TestCase):
    def test_the_map_page_is_the_one_the_catalog_renders(self):
        from action_platform.mcp import map as mcp_map

        page = (ROOT / "docs" / "reference_mcp_map.md").read_text(encoding="utf-8")

        self.assertEqual(page, mcp_map.render(mcp_map.build_tools()))

    def test_the_map_lists_every_domain_and_flow(self):
        from action_platform.mcp import catalog, map as mcp_map

        page = mcp_map.render(mcp_map.build_tools())

        for domain in catalog.DOMAINS:
            self.assertIn(f"### {domain}\n", page)

        self.assertIn("### Ship a change", page)


if __name__ == "__main__":
    unittest.main()

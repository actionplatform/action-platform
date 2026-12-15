"""The tools both MCP servers serve take the same parameters, with the same meaning, and say where they differ."""

import asyncio
import unittest
from pathlib import Path

from action_platform.remote.client import Remote
from tests.mcp.support import HAS_MCP

if HAS_MCP:
    from action_platform.mcp import convention, server

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ConventionTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))
        self.local = {t.name: t for t in asyncio.run(server.build(None).list_tools())}
        self.remote = {t.name: t for t in asyncio.run(server.build("").list_tools())}

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_a_shared_tool_does_not_diverge(self):
        self.assertEqual(convention.divergences(self.local, self.remote), [])

    def test_no_declared_tool_is_missing_from_a_server(self):
        self.assertEqual(convention.stale(self.local, self.remote), [])

    def test_a_changed_description_on_one_side_is_reported(self):
        tool = self.remote["scopes_get"]
        tool.input_schema["properties"]["name"]["description"] = "another meaning"

        problems = convention.divergences(self.local, self.remote)

        self.assertTrue(any(p.startswith("scopes_get.name") for p in problems))

    def test_an_undeclared_parameter_is_reported(self):
        tool = self.remote["scopes_list"]
        tool.input_schema["properties"]["extra"] = {"type": "string"}

        problems = convention.divergences(self.local, self.remote)

        self.assertTrue(any("scopes_list" in p and "extra" in p for p in problems))

    def test_a_shared_tool_nobody_declared_is_reported(self):
        original = dict(convention.VARIANTS)
        del convention.VARIANTS["scopes_list"]

        try:
            problems = convention.divergences(self.local, self.remote)
        finally:
            convention.VARIANTS.update(original)

        self.assertTrue(any(p.startswith("scopes_list:") for p in problems))

    def test_a_shared_tool_that_takes_an_app_id_takes_a_project_locally(self):
        for name in set(self.local) & set(self.remote):
            remote = self.remote[name].input_schema["properties"]
            local = self.local[name].input_schema["properties"]

            if "id" in remote and name not in {
                "pipelines_get",
                "pipelines_logs",
                "pipelines_queue",
                "pipelines_runs",
            }:
                with self.subTest(tool=name):
                    self.assertIn("project", local)

    def test_capabilities_shows_both_variants_of_a_shared_tool(self):
        from action_platform.mcp import catalog as describing

        described = describing.describe(self.local.values())
        tools = {t["name"]: t for d in described["domains"] for t in d["tools"]}

        self.assertEqual(
            tools["scopes_list"]["variants"],
            {"local": ["project"], "remote": ["id"], "differs": {}},
        )
        self.assertNotIn("variants", tools["deployments_readiness"])

    def test_use_mcp_carries_the_table_of_shared_tools(self):
        page = (ROOT / "docs" / "use_mcp.md").read_text(encoding="utf-8")

        self.assertIn(
            f"<!-- variants:start -->\n{convention.render_table()}\n<!-- variants:end -->",
            page,
        )


if __name__ == "__main__":
    unittest.main()

"""Every tool on both surfaces declares what it takes and what it answers with."""

import asyncio
import unittest

from action_platform.remote.client import Remote
from tests.mcp.support import HAS_MCP

if HAS_MCP:
    from action_platform.core.operations import OPERATIONS
    from action_platform.mcp import server


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class SurfaceTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_every_tool_has_input_and_output_schemas(self):
        for remote in (None, ""):
            tools = asyncio.run(server.build(remote).list_tools())

            self.assertGreaterEqual(len(tools), 17)

            for t in tools:
                with self.subTest(remote=remote, tool=t.name):
                    self.assertEqual(t.input_schema.get("type"), "object")
                    self.assertIsNotNone(t.output_schema, "no output schema")
                    self.assertTrue(t.description)
                    self.assertIsNotNone(t.annotations)

    def test_both_servers_offer_prompts(self):
        for remote, expected in ((None, "new_service"), ("", "new_app")):
            names = {p.name for p in asyncio.run(server.build(remote).list_prompts())}

            self.assertIn(expected, names)
            self.assertGreaterEqual(len(names), 6)

    def test_rules_ride_with_the_instructions(self):
        for remote in (None, ""):
            text = server.build(remote).instructions or ""

            self.assertIn("Git-flow always", text)
            self.assertIn("only through these tools", text)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class OperationNamesTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))

    def tearDown(self):
        Remote.from_credentials = self.original

    def test_a_resource_tool_is_a_declared_operation_or_a_marked_old_name(self):
        from action_platform.core.operations import OPERATIONS, resource_of

        old = {n for op in OPERATIONS.values() for n in op.legacy_mcp}

        for remote in (None, ""):
            for t in asyncio.run(server.build(remote).list_tools()):
                with self.subTest(remote=remote, tool=t.name):
                    if t.name in old:
                        self.assertTrue(t.description.startswith("Deprecated:"))
                    elif resource_of(t.name):
                        self.assertIn(t.name, OPERATIONS)

    def test_an_old_name_still_answers_next_to_the_new_one(self):
        names = {t.name for t in asyncio.run(server.build(None).list_tools())}

        self.assertLessEqual({"scopes_list", "list_scopes"}, names)
        self.assertLessEqual({"scopes_get"}, names)
        self.assertLessEqual(
            {"deployments_create", "deploy", "deployments_readiness", "readiness"},
            names,
        )
        self.assertLessEqual({"releases_create", "release"}, names)
        self.assertNotIn("releases_readiness", names)
        self.assertLessEqual(
            {"pipelines_runs", "ci_runs", "pipelines_get", "ci_run"}, names
        )
        self.assertLessEqual(
            {"pipelines_logs", "ci_log", "pipelines_queue", "ci_queue"}, names
        )

    def test_the_hosted_pipelines_tools_keep_their_old_names(self):
        names = {t.name for t in asyncio.run(server.build("").list_tools())}

        self.assertLessEqual(
            {
                "pipelines_get",
                "get_ci_run",
                "pipelines_logs",
                "get_ci_run_log",
                "pipelines_queue",
                "get_ci_queue",
                "pipelines_run",
                "run_ci",
                "pipelines_list",
                "pipelines_runs",
            },
            names,
        )
        self.assertFalse({"ci_runs", "ci_run", "ci_log", "ci_queue"} & names)

    def test_the_hosted_metrics_tool_keeps_insights_with_its_old_parameters(self):
        tools = {t.name: t for t in asyncio.run(server.build("").list_tools())}

        self.assertLessEqual({"metrics_delivery", "insights"}, set(tools))
        self.assertIn("since", tools["metrics_delivery"].input_schema["properties"])
        self.assertIn("period", tools["insights"].input_schema["properties"])
        self.assertNotIn("period", tools["metrics_delivery"].input_schema["properties"])
        self.assertTrue(
            tools["insights"].description.startswith(
                "Deprecated: `insights` is now `metrics_delivery`."
            )
        )


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ListingTest(unittest.TestCase):
    def setUp(self):
        self.original = Remote.from_credentials
        Remote.from_credentials = classmethod(lambda cls, s=None: Remote.__new__(cls))

    def tearDown(self):
        Remote.from_credentials = self.original

    def listed(self, remote):
        mcp = server.build(remote)
        answer = asyncio.run(mcp._handle_list_tools(None, None))

        return mcp, answer.tools

    def test_the_listing_has_no_deprecated_name(self):
        for remote in (None, ""):
            with self.subTest(remote=remote):
                _, tools = self.listed(remote)

                self.assertGreaterEqual(len(tools), 17)

                for t in tools:
                    self.assertFalse(t.description.startswith("Deprecated:"), t.name)

    def test_the_listing_has_no_duplicate_name_and_one_tool_per_operation(self):
        for remote in (None, ""):
            with self.subTest(remote=remote):
                _, tools = self.listed(remote)
                names = [t.name for t in tools]

                self.assertEqual(len(names), len(set(names)))

                for operation in OPERATIONS.values():
                    for old in operation.legacy_mcp:
                        self.assertNotIn(old, names)

    def test_a_deprecated_name_stays_registered_and_callable(self):
        mcp, tools = self.listed("")
        every = {t.name for t in asyncio.run(mcp.list_tools())}

        self.assertIn("list_scopes", every)
        self.assertNotIn("list_scopes", {t.name for t in tools})
        self.assertIn("scopes_list", {t.name for t in tools})

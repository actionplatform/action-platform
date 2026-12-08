"""The hosted pipelines tools: the new names, the old ones next to them, and what each reads from the app's CI."""

from __future__ import annotations

import asyncio
import json
import unittest
from typing import Any

from action_platform.core.operations import OPERATIONS
from tests.mcp.support import HAS_MCP
from tests.mcp.tools.test_remote import FakeRemote

PIPELINES = {
    "kind": "github_actions",
    "jobs": [
        {"name": "ci.yml", "kind": "workflow", "label": "CI"},
        {"name": "deploy.yml", "kind": "workflow", "label": "Deploy"},
    ],
    "runs": [{"job": "ci.yml", "number": 9, "status": "failure"}],
}


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class PipelinesToolsTest(unittest.TestCase):
    def setUp(self):
        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools

        self.fake = FakeRemote()
        self.fake.projects_rows = [
            {
                "id": "p1",
                "name": "Shop",
                "slug": "shop",
                "apps": [{"id": "d1", "registry_id": "a1", "name": "orders"}],
            }
        ]
        self.fake.ci_pipelines = lambda *a, **k: self.read(*a, **k)
        self.asked: list[tuple] = []
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, self.fake)

    def read(self, project, app, job=None, status=None, limit=50, organization=None):
        from action_platform.remote.schemas import CiPipelines

        self.asked.append((job, status, limit))

        return CiPipelines(**PIPELINES)

    def tools(self):
        return {t.name: t for t in asyncio.run(self.server.list_tools())}

    def call(self, tool: str, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool(tool, args))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    def test_every_pipelines_operation_with_a_platform_is_a_tool(self):
        declared = {n for n, op in OPERATIONS.items() if op.resource == "pipelines"}

        self.assertEqual(
            declared - set(self.tools()), {"pipelines_cancel", "pipelines_retry"}
        )

    def test_the_old_names_stay_next_to_the_new_ones(self):
        tools = self.tools()

        for old, new in (
            ("get_ci_run", "pipelines_get"),
            ("get_ci_run_log", "pipelines_logs"),
            ("get_ci_queue", "pipelines_queue"),
            ("run_ci", "pipelines_run"),
            ("get_ci_checks", "pipelines_checks"),
        ):
            with self.subTest(old=old):
                self.assertTrue(tools[old].description.startswith("Deprecated:"))
                self.assertIn(new, tools[old].description)
                self.assertFalse(tools[new].description.startswith("Deprecated:"))

    def test_the_local_old_names_are_not_on_the_platform(self):
        self.assertFalse(
            {"ci_runs", "ci_run", "ci_log", "ci_queue"} & set(self.tools())
        )

    def test_no_pipelines_tool_takes_a_kind_or_a_connection(self):
        for name, tool in self.tools().items():
            if name.startswith("pipelines_"):
                with self.subTest(tool=name):
                    self.assertFalse(
                        {"kind", "ci_host", "ci_host_id", "provider"}
                        & set(tool.input_schema["properties"])
                    )

    def test_list_answers_the_pipelines_the_platform_knows(self):
        found = self.call("pipelines_list", {"id": "a1"})

        self.assertEqual([j["name"] for j in found], ["ci.yml", "deploy.yml"])

    def test_runs_filters_by_status_and_pipeline(self):
        found = self.call(
            "pipelines_runs",
            {"id": "a1", "status": "failure", "pipeline": "ci.yml", "limit": 5},
        )

        self.assertEqual(found["runs"][0]["number"], 9)
        self.assertEqual(self.asked, [("ci.yml", "failure", 5)])

    def test_runs_default_to_every_pipeline(self):
        self.call("pipelines_runs", {"id": "a1"})

        self.assertEqual(self.asked, [(None, None, 20)])

    def test_get_logs_and_queue_answer_what_the_old_names_did(self):
        run = self.call("pipelines_get", {"id": "a1", "number": 9, "job": "app"})
        log = self.call("pipelines_logs", {"id": "a1", "number": 9, "job": "app"})
        queue = self.call("pipelines_queue", {"id": "a1"})

        self.assertEqual(run["run"]["number"], 9)
        self.assertEqual(log["text"], "boom")
        self.assertEqual(queue["kind"], "jenkins")

    def test_run_starts_the_pipeline_on_a_ref(self):
        started = self.call("pipelines_run", {"id": "a1", "ref": "main"})

        self.assertEqual(started["ref"], "main")
        self.assertEqual(self.fake.calls[-1][0], "run_ci")

    def test_the_reads_are_read_only_and_run_is_not(self):
        tools = self.tools()

        for name in (
            "pipelines_list",
            "pipelines_runs",
            "pipelines_get",
            "pipelines_logs",
            "pipelines_queue",
        ):
            self.assertTrue(tools[name].annotations.read_only_hint, name)

        self.assertFalse(tools["pipelines_run"].annotations.read_only_hint)
        self.assertTrue(tools["pipelines_run"].annotations.open_world_hint)

"""The deployments tools: one deployment by id or the app's latest, read without a job id."""

from __future__ import annotations

import asyncio
import json
import unittest
from typing import Any

from action_platform.core.operations import OPERATIONS
from action_platform.remote.schemas import JobLogs
from tests.mcp.support import HAS_MCP
from tests.mcp.tools.test_remote import FakeRemote

if HAS_MCP:
    from mcp.server.mcpserver.exceptions import ToolError


def row(id: str, status: str, when: str, job: str | None = "j9") -> dict[str, Any]:
    return {
        "id": id,
        "target": "lambda",
        "kind": "aws/lambda",
        "stage": "prod",
        "version": "1.4.0",
        "status": status,
        "executor": "platform",
        "job_id": job,
        "started_at": when,
    }


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class DeploymentsToolsTest(unittest.TestCase):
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
        self.fake.deployments_rows = [
            row("old", "success", "2026-12-01T10:00:00"),
            row("new", "running", "2026-12-02T10:00:00", job="j-new"),
        ]
        self.pages: list[tuple[str, int]] = []
        self.fake.job_logs = self.job_logs
        self.server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(self.server, self.fake)

    def job_logs(self, id: str, after: int = 0, limit: int = 1000) -> JobLogs:
        self.pages.append((id, after))

        return JobLogs(
            lines=[{"seq": after, "line": "building"}],
            next=after + 1,
            status="done",
            finished=True,
        )

    def call(self, tool: str, args: dict[str, Any]):
        result = asyncio.run(self.server.call_tool(tool, args))

        if result.structured_content:
            return result.structured_content.get("result", result.structured_content)

        return json.loads(result.content[0].text)

    def test_every_deployments_operation_is_a_tool_and_destroy_is_not(self):
        names = {t.name for t in asyncio.run(self.server.list_tools())}
        declared = {n for n, op in OPERATIONS.items() if op.resource == "deployments"}

        self.assertEqual(
            declared - names, {"deployments_readiness", "deployments_destroy"}
        )
        self.assertNotIn("deployments_destroy", names)

    def test_the_old_names_stay_next_to_the_new_ones(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        for old, new in (
            ("deploy", "deployments_create"),
            ("rollback", "deployments_rollback"),
            ("list_deployments", "deployments_list"),
            ("record_deployment", "deployments_record"),
        ):
            with self.subTest(old=old):
                self.assertTrue(tools[old].description.startswith("Deprecated:"))
                self.assertIn(new, tools[old].description)
                self.assertFalse(tools[new].description.startswith("Deprecated:"))

    def test_get_answers_the_latest_without_a_job_id(self):
        found = self.call("deployments_get", {"id": "a1"})

        self.assertEqual(found["id"], "new")
        self.assertNotIn("job_id", found)
        self.assertNotIn("j-new", json.dumps(found))

    def test_get_by_id_and_an_unknown_id(self):
        self.assertEqual(
            self.call("deployments_get", {"id": "a1", "deployment": "old"})["id"], "old"
        )

        with self.assertRaises(ToolError) as caught:
            asyncio.run(
                self.server.call_tool(
                    "deployments_get", {"id": "a1", "deployment": "nope"}
                )
            )

        self.assertIn("no deployment 'nope'", str(caught.exception))

    def test_get_without_any_deployment_says_so(self):
        self.fake.deployments_rows = []

        with self.assertRaises(ToolError) as caught:
            asyncio.run(self.server.call_tool("deployments_get", {"id": "a1"}))

        self.assertIn("no deployments yet", str(caught.exception))

    def test_status_names_the_lifecycle_status(self):
        latest = self.call("deployments_status", {"id": "a1"})
        old = self.call("deployments_status", {"id": "a1", "deployment": "old"})

        self.assertEqual((latest["status"], latest["finished"]), ("running", False))
        self.assertEqual((old["status"], old["finished"]), ("succeeded", True))

    def test_logs_read_the_job_of_the_deployment_and_hide_it(self):
        page = self.call("deployments_logs", {"id": "a1", "after": 3})

        self.assertEqual(self.pages, [("j-new", 3)])
        self.assertEqual(page["status"], "succeeded")
        self.assertEqual(page["next"], 4)
        self.assertNotIn("j-new", json.dumps(page))

    def test_logs_of_a_deployment_made_outside_the_platform_say_so(self):
        self.fake.deployments_rows = [row("ci", "success", "2026-12-01T10:00:00", None)]

        with self.assertRaises(ToolError) as caught:
            asyncio.run(self.server.call_tool("deployments_logs", {"id": "a1"}))

        self.assertIn("no log here", str(caught.exception))

    def test_wait_answers_at_once_for_a_finished_deployment(self):
        done = self.call("deployments_wait", {"id": "a1", "deployment": "old"})

        self.assertEqual((done["status"], done["finished"]), ("succeeded", True))

    def test_wait_gives_up_after_the_timeout(self):
        still = self.call("deployments_wait", {"id": "a1", "timeout": 0})

        self.assertEqual((still["status"], still["finished"]), ("running", False))

    def test_wait_refuses_a_timeout_past_the_limit(self):
        with self.assertRaises(ToolError):
            asyncio.run(
                self.server.call_tool("deployments_wait", {"id": "a1", "timeout": 5000})
            )

    def test_wait_defaults_to_a_short_timeout(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}
        schema = tools["deployments_wait"].input_schema

        self.assertEqual(schema["properties"]["timeout"]["default"], 60)

    def test_wait_points_to_status_for_polling(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        self.assertIn("deployments_status", tools["deployments_wait"].description)
        self.assertIn("deployments_wait", tools["deployments_status"].description)

    def test_no_new_tool_mentions_a_job(self):
        tools = {t.name: t for t in asyncio.run(self.server.list_tools())}

        for name in ("get", "status", "logs", "wait"):
            with self.subTest(tool=name):
                tool = tools[f"deployments_{name}"]
                text = json.dumps([tool.description, tool.input_schema]).lower()

                self.assertNotIn("job", text)

    def test_list_asks_for_a_few_deployments_by_default(self):
        self.call("deployments_list", {"id": "a1"})

        name, args, kwargs = self.fake.calls[-1]

        self.assertEqual(name, "deployments")
        self.assertEqual(kwargs, {"limit": 10, "stage": None, "target": None})

    def test_list_passes_its_filters(self):
        self.call(
            "deployments_list",
            {
                "id": "a1",
                "sync": False,
                "limit": 3,
                "stage": "prod",
                "target": "lambda",
            },
        )

        name, args, kwargs = self.fake.calls[-1]

        self.assertEqual(name, "deployments")
        self.assertEqual(kwargs, {"limit": 3, "stage": "prod", "target": "lambda"})

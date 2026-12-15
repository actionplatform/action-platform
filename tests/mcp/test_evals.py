"""The golden tasks cover every catalog domain and the runner scores a model's tool choices without asking one."""

import contextlib
import io
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.mcp.support import HAS_MCP

if HAS_MCP:
    from action_platform.mcp import catalog
    from tests.mcp.evals import __main__ as cli, anthropic, runner

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class GoldenTasksTest(unittest.TestCase):
    def test_every_catalog_domain_has_a_golden_task(self):
        covered = {t.domain for t in runner.load()}

        self.assertEqual(set(catalog.DOMAINS) - covered, set())

    def test_every_task_names_a_domain_of_the_catalog_and_a_tool(self):
        for task in runner.load():
            with self.subTest(task=task.task):
                self.assertIn(task.domain, catalog.DOMAINS)
                self.assertTrue(task.tools)

    def test_every_task_has_an_expected_tool_the_models_see(self):
        served = {t["name"] for t in runner.definitions(True)} | {
            t["name"] for t in runner.definitions(False)
        }

        for task in runner.load():
            with self.subTest(task=task.task):
                self.assertTrue(served & set(task.tools))

    def test_the_definitions_leave_out_deprecated_names(self):
        for tool in runner.definitions(True):
            self.assertFalse(tool["description"].startswith("Deprecated:"))
            self.assertEqual(tool["input_schema"]["type"], "object")

    def test_the_page_says_how_to_add_a_task(self):
        page = (ROOT / "docs" / "contribute_development.md").read_text(encoding="utf-8")

        self.assertIn("golden_tasks.json", page)
        self.assertIn("python -m tests.mcp.evals", page)


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class ScoreTest(unittest.TestCase):
    TASK = (
        runner.Task("deploy 0.3.1 to staging", ("deployments_create",), "deploy")
        if HAS_MCP
        else None
    )

    def test_the_first_tool_decides_the_task(self):
        self.assertTrue(runner.score(self.TASK, ["deployments_create"]).passed)
        self.assertTrue(
            runner.score(self.TASK, ["deployments_create", "apps_diagnose"]).passed
        )
        self.assertFalse(
            runner.score(self.TASK, ["apps_diagnose", "deployments_create"]).passed
        )

    def test_no_tool_fails(self):
        self.assertFalse(runner.score(self.TASK, []).passed)

    def test_recall_is_the_share_of_expected_tools_chosen(self):
        two = runner.Task("t", ("a", "b"), "orient")

        self.assertEqual(runner.score(two, ["a"]).recall, 0.5)
        self.assertEqual(runner.score(two, ["a", "b"]).recall, 1.0)

    def test_a_run_reports_the_accuracy_and_the_failing_tasks(self):
        tools = [{"name": "deployments_create"}, {"name": "releases_create"}]
        tasks = [
            runner.Task("deploy 0.3.1 to staging", ("deployments_create",), "deploy"),
            runner.Task("cut a minor release", ("releases_create",), "release"),
            runner.Task("who am I", ("organizations_whoami",), "orient"),
        ]
        asked: list[str] = []

        def choose(task: str, offered: list) -> list[str]:
            asked.append(task)

            return ["deployments_create"]

        report = runner.run(choose, tools, tasks)

        self.assertEqual(asked, ["deploy 0.3.1 to staging", "cut a minor release"])
        self.assertEqual(report.accuracy, 0.5)
        self.assertEqual([r.task.task for r in report.failing], ["cut a minor release"])
        self.assertEqual([t.task for t in report.skipped], ["who am I"])
        self.assertIn("accuracy 50%", report.render())
        self.assertIn("FAIL 'cut a minor release'", report.render())
        self.assertIn("release: 0/1", report.render())


@unittest.skipUnless(HAS_MCP, "mcp is not installed")
class OnDemandTest(unittest.TestCase):
    def test_without_a_key_no_model_is_asked(self):
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            self.assertRaises(anthropic.Missing),
        ):
            anthropic.chooser(model="m")

    def test_without_a_model_no_model_is_asked(self):
        with (
            mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}, clear=True),
            self.assertRaises(anthropic.Missing),
        ):
            anthropic.chooser()

    def test_the_command_stops_before_asking_when_nothing_is_set(self):
        err = io.StringIO()

        with (
            mock.patch.dict(os.environ, {}, clear=True),
            contextlib.redirect_stderr(err),
        ):
            self.assertEqual(cli.main([]), 2)

        self.assertIn("no model asked", err.getvalue())

    def test_the_command_scores_what_the_model_chooses(self):
        out = io.StringIO()

        with (
            mock.patch.object(
                anthropic, "chooser", return_value=lambda task, tools: ["capabilities"]
            ),
            contextlib.redirect_stdout(out),
        ):
            code = cli.main(["--model", "m", "--domain", "orient"])

        self.assertEqual(code, 0)
        self.assertIn("accuracy", out.getvalue())

    def test_the_command_fails_below_the_accuracy_asked(self):
        with (
            mock.patch.object(
                anthropic, "chooser", return_value=lambda task, tools: ["capabilities"]
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = cli.main(["--model", "m", "--min-accuracy", "0.99"])

        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import ci
from action_platform.remote import client
from action_platform.remote.schemas import (
    CiChecks,
    CiLogChunk,
    CiPipelineRun,
    CiPipelines,
)
from tests.support import TempCase


class Project:
    id = "p1"
    slug = "p"
    organization = None
    apps = []


class App:
    id = "d1"
    registry_id = "a1"


Project.apps = [App()]


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def projects(self, organization=None):
        return [Project()]

    def ci_pipelines(self, project, app, job, status, limit, organization=None):
        self.calls.append(("pipelines", job, status, limit))

        return CiPipelines(
            kind="github_actions",
            jobs=[],
            runs=[CiPipelineRun(job="ci.yml", number=9, status="failure")],
        )

    def ci_checks(self, project, app, ref=None, organization=None):
        self.calls.append(("checks", ref))

        return CiChecks(
            kind="github_actions",
            ref=ref or "main",
            checks=[{"name": "test", "status": "failure", "run": 9, "job": "12"}],
        )

    def ci_log(self, project, app, number, job, start, node, organization=None):
        self.calls.append(("log", number, job, start, node))

        return CiLogChunk(text="boom\n", next_start=5, more=start == 0)


class RemoteCiCommandsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.platform = Platform()
        self.patch(
            client.Remote, "from_credentials", classmethod(lambda cls: self.platform)
        )
        self.runner = CliRunner()

    def test_pipelines_are_read_by_status(self):
        result = self.runner.invoke(
            ci.app, ["pipelines", "a1", "--status", "failure", "--limit", "5"]
        )

        self.assertEqual(json.loads(result.output)["runs"][0]["number"], 9)
        self.assertEqual(self.platform.calls, [("pipelines", None, "failure", 5)])

    def test_checks_name_the_run_and_job_of_a_failure(self):
        result = self.runner.invoke(ci.app, ["checks", "a1", "--ref", "7"])

        body = json.loads(result.output)
        self.assertEqual((body["ref"], body["checks"][0]["job"]), ("7", "12"))
        self.assertEqual(self.platform.calls, [("checks", "7")])

    def test_the_log_of_the_latest_failed_run_is_printed(self):
        result = self.runner.invoke(ci.app, ["run-log", "a1"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("boom", result.output)
        self.assertIn("--start 5", result.output)
        self.assertEqual(
            self.platform.calls,
            [("pipelines", None, "failure", 1), ("log", 9, "ci.yml", 0, None)],
        )

    def test_a_job_of_a_run_is_read_by_node(self):
        result = self.runner.invoke(
            ci.app, ["run-log", "a1", "9", "--node", "12", "--start", "5"]
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(self.platform.calls, [("log", 9, "", 5, "12")])

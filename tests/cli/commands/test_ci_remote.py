from __future__ import annotations

import json

from typer.testing import CliRunner

from action_platform.cli.commands import ci
from action_platform.core.exception import ConfigError
from action_platform.remote import client
from action_platform.remote.schemas import (
    CiChecks,
    CiHostActivity,
    CiLogChunk,
    CiPipelineRun,
    CiPipelines,
    CiRunDetail,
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

    def ci_run(self, project, app, number, job, organization=None):
        self.calls.append(("run", number, job))

        return CiRunDetail(
            run=CiPipelineRun(job=job, number=number, status="queued"),
            job={"name": job, "kind": "ci", "label": "CI"},
            waiting="Waiting for next available executor",
        )

    def ci_queue(self, project, app, organization=None):
        self.calls.append(("queue",))

        return CiHostActivity(
            id="c1",
            name="Jenkins",
            kind="jenkins",
            queue=[{"why": "Waiting for next available executor"}],
            executors=[{"node": "built-in", "busy": True, "number": 9}],
        )

    def ci_log(
        self,
        project,
        app,
        number,
        job,
        start,
        node,
        organization=None,
        tail=False,
        limit=None,
    ):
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
        self.patch(ci.ci, "runner", self.no_local_ci)

    def no_local_ci(self, kind="", options=None):
        raise ConfigError("jenkins: set AP_JENKINS_URL or the plugin's url option")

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

    def test_runs_of_an_app_are_read_through_the_platform(self):
        result = self.runner.invoke(ci.app, ["runs", "--app", "a1", "--limit", "5"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)["runs"][0]["number"], 9)
        self.assertEqual(self.platform.calls, [("pipelines", None, None, 5)])

    def test_one_run_of_an_app_is_read_through_the_platform(self):
        result = self.runner.invoke(ci.app, ["run", "ci.yml", "9", "--app", "a1"])

        self.assertEqual(result.exit_code, 0, result.output)
        body = json.loads(result.output)
        self.assertEqual(body["run"]["status"], "queued")
        self.assertEqual(body["waiting"], "Waiting for next available executor")
        self.assertEqual(self.platform.calls, [("run", 9, "ci.yml")])

    def test_the_latest_run_of_an_app_is_its_newest_pipeline_run(self):
        result = self.runner.invoke(ci.app, ["run", "--app", "a1"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            self.platform.calls,
            [("pipelines", None, None, 1), ("run", 9, "ci.yml")],
        )

    def test_the_queue_of_an_app_is_read_through_the_platform(self):
        result = self.runner.invoke(ci.app, ["queue", "--app", "a1"])

        self.assertEqual(result.exit_code, 0, result.output)
        body = json.loads(result.output)
        self.assertEqual(body["executors"][0]["number"], 9)
        self.assertEqual(body["queue"][0]["why"], "Waiting for next available executor")
        self.assertEqual(self.platform.calls, [("queue",)])

    def test_without_an_app_the_local_ci_setting_is_still_required(self):
        result = self.runner.invoke(ci.app, ["queue"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("AP_JENKINS_URL", str(result.exception))
        self.assertEqual(self.platform.calls, [])

    def test_runs_without_an_app_or_a_job_are_refused(self):
        result = self.runner.invoke(ci.app, ["runs"])

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("name the job", f"{result.output}{result.exception}")
        self.assertEqual(self.platform.calls, [])

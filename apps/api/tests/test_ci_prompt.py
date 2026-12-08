"""The failed CI run brief: built from the run, its failed stages, its log tail, its tests and its CI configuration, with the permission of reading the run."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.abc.ci_runner import LogChunk, Stage
from action_platform.core.context import Run
from app.schemas.ci import CiStage
from app.services.ci.prompt import commands_in, failed_stages, tail_of
from tests.test_briefs import ToolsExist
from tests.test_ci_pipelines import CI_JOB, FakeRunner, PipelinesCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

try:
    from action_platform.mcp.server import MCPServer
except ImportError:
    MCPServer = None

FAILED_LOG = (
    "Started by user ana\n"
    "[Pipeline] sh\n"
    "+ npm ci\n"
    "\x1b[32madded 120 packages\x1b[0m\n"
    "+ npm test\n"
    "export GH_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123456789\n"
    "FAIL src/app.test.ts\n"
    "  expected 2, received 3\n"
    "Finished: FAILURE\n"
)
JENKINSFILE = "pipeline { stages { stage('Test') { steps { sh 'npm test' } } } }\n"


class FailedRunner(FakeRunner):
    def stages(self, job: str, number: int) -> list[Stage]:
        return [
            Stage(id="1", name="Build", status="SUCCESS"),
            Stage(id="2", name="Test", status="FAILED"),
            Stage(id="3", name="unit", status="FAILED", parent_id="2"),
        ]

    def log(self, job, number, start=0, node=None, limit=None) -> LogChunk:
        self.calls.append(("log", job, number, start, node))
        data = FAILED_LOG.encode()

        return LogChunk(
            text=data[start:].decode(), next_start=len(data), more=False, start=start
        )


class Reader:
    def __init__(self) -> None:
        self.read: list[tuple[str, str, str]] = []

    def file(self, repo: str, ref: str, path: str) -> str | None:
        self.read.append((repo, ref, path))

        return JENKINSFILE if path == "Jenkinsfile" else None


class HelpersTest(unittest.TestCase):
    def test_commands_come_from_the_runner_s_own_echo(self):
        self.assertEqual(
            commands_in("+ npm ci\nx\n+ npm test\n+ npm ci\n", "jenkins"),
            ["npm test", "npm ci"],
        )
        self.assertEqual(
            commands_in(
                "2026-11-25T10:00:00.1Z ##[group]Run pytest -q\n$ make\n",
                "github_actions",
            ),
            ["pytest -q"],
        )
        self.assertEqual(commands_in("$ make test\n", "gitlab_ci"), ["make test"])

    def test_the_tail_keeps_the_last_lines(self):
        text, cut = tail_of("\n".join(str(n) for n in range(400)))

        self.assertTrue(cut)
        self.assertEqual(text.splitlines()[-1], "399")
        self.assertEqual(len(text.splitlines()), 150)
        self.assertEqual(tail_of("a\nb"), ("a\nb", False))

    def test_only_the_innermost_failed_stage_is_named(self):
        stages = [
            CiStage(id="2", name="Test", status="FAILED"),
            CiStage(id="3", name="unit", status="FAILED", parent_id="2"),
            CiStage(id="4", name="lint", status="SUCCESS"),
        ]

        self.assertEqual([s.name for s in failed_stages(stages)], ["unit"])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CiPromptTest(ToolsExist, PipelinesCase):
    def setUp(self):
        super().setUp()
        self.runner.__class__ = FailedRunner
        self.reader = Reader()
        reading = mock.patch(
            "app.services.ci.prompt.host_reader", return_value=self.reader
        )
        reading.start()
        self.addCleanup(reading.stop)
        self.url = f"{self.base}/7/prompt"
        from app.repositories.configuration.config_store import ConfigStore

        store = ConfigStore(self.app.state.db)
        with self.app.state.db.session() as s:
            from app.core.db.models import App

            registry_id = s.get(App, "a1").registry_id
        data = store.get(registry_id) or {}
        data["project"] = {"name": "demo", "language": "node"}
        store.set(registry_id, data)

    def prompt(self, **headers) -> str:
        res = self.client.get(
            self.url, params={"job": CI_JOB}, headers={**self.h(), **headers}
        )
        self.assertEqual(res.status_code, 200, res.text)

        return res.text

    def test_the_brief_carries_the_run_the_stage_the_log_and_the_config(self):
        self.as_viewer()
        res = self.client.get(self.url, params={"job": CI_JOB}, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        text = res.text
        self.assertIn("# Fix the failed CI run #7 of demo", text)
        self.assertIn("- Runner: Jenkins (`jenkins`).", text)
        self.assertIn(f"- Job: CI `{CI_JOB}`", text)
        self.assertIn("- Ref: `main`.", text)
        self.assertIn("- Commit: `abc1234`.", text)
        self.assertIn("- `unit` (in `Test`): failed, node `3`", text)
        self.assertIn("expected 2, received 3", text)
        self.assertIn("```sh\nnpm ci\nnpm test\n```", text)
        self.assertIn("The CI configuration `Jenkinsfile` at the run's commit:", text)
        self.assertIn("sh 'npm test'", text)
        self.assertIn("1 test failed of 10", text)
        self.assertIn("- Language (platform.toml): `node`.", text)
        self.assertIn("[Pipeline] sh", text)
        self.assertIn("`TOKEN=****`", text)
        self.assertIn("`STAGE=dev`", text)
        self.assertIn("## Ship the fix through the platform", text)
        self.assertIn("`branches_push`", text)
        self.assertIn("`action-platform push`", text)
        self.assertNotIn("git push", text)
        self.assertIn("## Rules you must follow", text)
        self.assertNotIn("ghp_abcdefghij", text)
        self.assertNotIn("glpat-", text)
        self.assertNotIn("\x1b[", text)
        self.assertEqual(self.reader.read[0][1:], ("abc1234", "Jenkinsfile"))
        self.assertIn(("log", CI_JOB, 7, 0, None), self.runner.calls)

    def test_json_answers_the_markdown(self):
        res = self.client.get(
            self.url,
            params={"job": CI_JOB},
            headers={**self.h(), "accept": "application/json"},
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn("## Log tail", res.json()["markdown"])

    def test_without_commands_or_config_it_says_so_and_invents_none(self):
        self.reader.file = lambda repo, ref, path: None

        with mock.patch.object(
            FailedRunner,
            "log",
            return_value=LogChunk(text="boom\n", next_start=5, more=False),
        ):
            text = self.prompt()

        self.assertIn("Neither the log nor a CI configuration", text)
        self.assertNotIn("```sh", text)

    def test_a_run_that_did_not_fail_is_refused(self):
        with mock.patch.object(
            FailedRunner, "run", return_value=Run(number=7, status="success")
        ):
            res = self.client.get(self.url, params={"job": CI_JOB}, headers=self.h())

        self.assertEqual(res.status_code, 400)
        self.assertIn("failed run", res.text)

    def test_the_read_permission_of_the_run_applies(self):
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            s.add(App(id="a2", project_id="p1", registry_id="r2", name="other"))
        elsewhere = self.token(f"read org:{self.org['id']} project:p1 app:a2")
        mine = self.token(f"read org:{self.org['id']} project:p1 app:a1")

        self.assertEqual(
            self.client.get(
                self.url, params={"job": CI_JOB}, headers=self.h(mine)
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                self.url, params={"job": CI_JOB}, headers=self.h(elsewhere)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"{self.base}/7/prompt", params={"job": "nope"}, headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/zz/ci/runs/7/prompt", headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get(self.url).status_code, 401)

    @unittest.skipUnless(MCPServer, "mcp is not installed")
    def test_the_brief_names_only_registered_tools(self):
        from app.services.ci.prompt import CiFixPrompt

        built: list[CiFixPrompt] = []

        class Kept(CiFixPrompt):
            def __init__(self, pipelines) -> None:
                super().__init__(pipelines)
                built.append(self)

        with mock.patch("app.api.routes.projects.ci.CiFixPrompt", Kept):
            self.prompt()

        (builder,) = built
        self.assertIn("pipelines_logs", builder.tools)
        self.assertIn("branches_start", builder.tools)
        self.assertIn("branches_push", builder.tools)
        self.assertToolsExist(builder.tools)

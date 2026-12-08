"""App › Deployments › Copy prompt: one deployment as the brief that makes a coding agent fix it."""

from __future__ import annotations

import json
import unittest
from datetime import datetime

from action_platform.abc.ci_runner import LogChunk, Stage
from tests.test_briefs import ToolsExist
from tests.test_ci_pipelines import CD_JOB, PipelinesCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1/deployments"
SECRET = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeployFixPromptTest(PipelinesCase, ToolsExist):
    def setUp(self):
        super().setUp()
        self.runner.stages = lambda job, number: [
            Stage(id="1", name="Build", status="success"),
            Stage(id="2", name="Deploy", status="failure"),
            Stage(id="3", name="upload", status="failure", parent_id="2"),
        ]
        self.runner.log_tail = lambda job, number, node=None, limit=None: LogChunk(
            text="".join(f"step {i}\n" for i in range(300))
            + f"push failed: token {SECRET}\n",
            next_start=10,
            more=False,
        )
        self.seed()

    def seed(self) -> None:
        from app.core.db.models import (
            Deployment,
            Job,
            JobLog,
            Release,
            ReleaseReadiness,
        )

        with self.app.state.db.session() as s:
            s.add(
                Release(
                    id="r1",
                    app_id="a1",
                    tag="v1.2.0",
                    version="1.2.0",
                    source="platform",
                )
            )
            s.add(
                ReleaseReadiness(
                    id="rr1",
                    release_id="r1",
                    stage="dev",
                    status="done",
                    ok=False,
                    checks=json.dumps(
                        [
                            {"id": "config.valid", "ok": True, "detail": ""},
                            {
                                "id": "target.credentials",
                                "ok": False,
                                "detail": "no AWS role for dev",
                                "severity": "error",
                                "fix": "connect the AWS account",
                                "target": "dev",
                            },
                        ]
                    ),
                    checked_at=datetime(2026, 11, 25, 11),
                )
            )
            s.add(
                Job(
                    id="job-9",
                    kind="deploy",
                    status="failed",
                    organization_id=self.org["id"],
                    app_id="a1",
                    error="deploy failed",
                )
            )
            s.add_all(
                [
                    JobLog(job_id="job-9", seq=0, line="dispatching team/demo-deploy"),
                    JobLog(job_id="job-9", seq=1, line=f"auth {SECRET}"),
                ]
            )
            s.add(
                Deployment(
                    id="d-old",
                    app_id="a1",
                    target="dev",
                    kind="aws-lambda",
                    stage="dev",
                    version="1.1.0",
                    status="verified",
                    executor="platform",
                    external_ref="job-1",
                    url="https://old.example.com",
                    started_at=datetime(2026, 11, 20, 9),
                )
            )
            s.add(
                Deployment(
                    id="d-fail",
                    app_id="a1",
                    target="dev",
                    kind="aws-lambda",
                    stage="dev",
                    version="1.2.0",
                    release_id="r1",
                    status="failure",
                    executor="platform",
                    external_ref="job-9",
                    job_id="job-9",
                    url="https://ci.acme.io/job/demo-deploy/3/",
                    error=f"build 3 failed with {SECRET}",
                    started_at=datetime(2026, 11, 25, 11, 59),
                    finished_at=datetime(2026, 11, 25, 12, 10),
                )
            )

    def prompt(self, id: str = "d-fail", accept: str = "text/markdown"):
        return self.client.get(
            f"{BASE}/{id}/prompt", headers={**self.h(), "Accept": accept}
        )

    def test_markdown_carries_every_fact_and_masks_secrets(self):
        res = self.prompt()
        text = res.text

        self.assertEqual(res.status_code, 200, text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        self.assertIn("# Fix the failed deploy of demo v1.2.0 to dev", text)

        for heading in (
            "## Goal",
            "## Context",
            "## Deployment",
            "## Error",
            "## Platform job log",
            "## Readiness of v1.2.0 for dev",
            "## CI run",
            "## Last successful deploy of this target",
            "## Next steps",
            "## Rules you must follow",
            "## Verification",
            "## Final checklist",
        ):
            self.assertIn(heading, text)

        self.assertNotIn(SECRET, text)
        self.assertIn("build 3 failed with ****", text)
        self.assertIn("auth ****", text)
        self.assertIn("push failed: token ****", text)
        self.assertIn("Target: `dev`, kind `aws-lambda`, run by `jenkins`", text)
        self.assertIn(f"job `{CD_JOB}`", text)
        self.assertIn("Version: `1.2.0`, release tag `v1.2.0`", text)
        self.assertIn("Verdict: `blocked`", text)
        self.assertIn("`target.credentials` [dev] (error): no AWS role for dev.", text)
        self.assertIn("Fix: connect the AWS account", text)
        self.assertNotIn("`config.valid`", text)
        self.assertIn(
            f"Run `{CD_JOB}` #3, status `failure`: https://ci.acme.io/job/demo-deploy/3/",
            text,
        )
        self.assertIn("Failed stage or job: `upload` (node `3`)", text)
        self.assertIn("earlier lines left out", text)
        self.assertNotIn("step 100\n", text)
        self.assertIn("step 299", text)
        self.assertIn("Version `1.1.0`, status `verified`", text)
        self.assertIn("https://old.example.com", text)
        self.assertIn("`pipelines_logs` with number 3", text)
        self.assertIn("`deployments_create` with id", text)

    def test_json_when_accepted(self):
        body = self.prompt(accept="application/json").json()

        self.assertEqual(set(body), {"markdown"})
        self.assertIn("## Next steps", body["markdown"])

    def test_every_tool_it_names_exists(self):
        from app.core.db.models import App
        from app.repositories.workspace.source import get_registry
        from app.services.ci.pipelines import Pipelines
        from app.services.ci.service import CiService
        from app.services.deployments.prompt import DeployFixPrompt
        from app.services.workspace.app_context import AppContext

        context = AppContext(get_registry())

        with self.app.state.db.session() as s:
            pipelines = Pipelines(CiService(s, self.app.state.sealer, context), context)
            builder = DeployFixPrompt(s, pipelines)
            builder.build(self.org["id"], s.get(App, "a1"), "d-fail")

        self.assertIn("deployments_create", builder.tools)
        self.assertIn("releases_create", builder.tools)
        self.assertIn("apps_diagnose", builder.tools)
        self.assertIn("pipelines_logs", builder.tools)
        self.assertToolsExist(builder.tools)

    def test_a_deployment_that_did_not_fail_says_so(self):
        text = self.prompt("d-old").text

        self.assertIn("# Review the deploy of demo v1.1.0 to dev", text)
        self.assertIn("This deployment did not fail: its status is `verified`", text)
        self.assertIn("None recorded for this target and stage", text)

    def test_the_ci_not_answering_still_gives_the_brief(self):
        from action_platform.core.exception import ProviderError

        def down(job, limit=50):
            raise ProviderError("jenkins is down")

        self.runner.runs = down

        text = self.prompt().text

        self.assertIn("The CI did not answer everything", text)
        self.assertIn("## Error", text)

    def test_viewers_read_it_and_out_of_reach_is_404(self):
        self.as_viewer()

        self.assertEqual(self.prompt().status_code, 200)
        self.assertEqual(self.prompt("nope").status_code, 404)
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/apps/a1/deployments/d-fail/prompt",
                headers=self.h(),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"{BASE}/d-fail/prompt", headers={}).status_code, 401
        )

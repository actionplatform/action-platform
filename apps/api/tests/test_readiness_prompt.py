"""The readiness prompt: a blocked release's failed checks for a stage as a Markdown brief, who may read it and the tools it names."""

from __future__ import annotations

import unittest

from action_platform.core.context import Check
from tests import test_readiness
from tests.test_access import GateCase
from tests.test_briefs import MCPServer, ToolsExist

SECRET = "ghp_" + "a" * 36
PROD = [
    Check(
        "deploy.stage",
        False,
        "no scope 'prod'",
        level="static",
        fix="create the scope first — no scope, no deploy",
    ),
    Check(
        "manifest.pyproject.toml",
        False,
        "pyproject.toml declares 1.2.2, the release is 1.2.3",
        level="static",
        fix="set version = 1.2.3 in pyproject.toml and re-tag",
    ),
    Check(
        "lockfile.package.json",
        False,
        "package.json has no lockfile beside it",
        level="static",
        severity="warning",
        fix="commit one of package-lock.json",
    ),
    Check(
        "aws.permissions",
        False,
        f"may not lambda:GetLayerVersion token {SECRET}",
        target="lambda",
    ),
    Check("aws.credentials", True, "ok", target="lambda"),
]


class Case(GateCase):
    stored = test_readiness.ReadinessTest.stored

    def setUp(self):
        super().setUp()
        from app.repositories.releases import ReleaseStore

        self.registry_id = self.register()
        self.base = "/api/v1/projects/p1/apps/a1"

        with self.app.state.db.session() as s:
            self.release_id = ReleaseStore(s).ensure("a1", "v1.2.3", "git").id


class ReadinessPromptTest(Case):
    def prompt(
        self, query: str = "", accept: str = "text/markdown", tag: str = "v1.2.3"
    ):
        return self.client.get(
            f"{self.base}/releases/{tag}/readiness/prompt{query}",
            headers={**self.h(), "Accept": accept},
        )

    def role(self, role: str) -> None:
        from app.core.db.models import Member

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": role})

    def test_the_failed_checks_with_the_fix_each_reports(self):
        self.stored("dev", [Check("aws.credentials", True, "ok")])
        self.stored("prod", PROD)

        res = self.prompt()

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        text = res.text
        self.assertIn("# Unblock release v1.2.3 of", text)
        self.assertIn("Stage `prod`: blocked", text)
        self.assertNotIn("Stage `dev`", text)
        self.assertIn("`deploy.stage` (static): no scope 'prod'", text)
        self.assertIn(
            "Fix the check reports: set version = 1.2.3 in pyproject.toml and re-tag",
            text,
        )
        self.assertIn("**Warnings (do not block the deploy)**", text)
        self.assertIn("`lockfile.package.json`", text)
        self.assertIn("`aws.permissions` (target, target `lambda`)", text)
        self.assertIn("The check reports no fix", text)
        self.assertNotIn("`aws.credentials`", text)
        self.assertIn("## Rules you must follow", text)
        self.assertIn("## Final checklist", text)

    def test_a_secret_in_a_detail_is_masked(self):
        self.stored("prod", PROD)

        self.assertNotIn(SECRET, self.prompt().text)
        self.assertIn("****", self.prompt().text)

    def test_one_stage_or_every_failing_stage(self):
        self.stored(
            "dev", [Check("manifest.pyproject.toml", False, "differs", level="static")]
        )
        self.stored("prod", PROD)

        both = self.prompt().text
        only = self.prompt("?stage=dev").text

        self.assertIn("Stage `dev`: blocked", both)
        self.assertIn("Stage `prod`: blocked", both)
        self.assertIn("Stage `dev`: blocked", only)
        self.assertNotIn("Stage `prod`", only)

    def test_how_to_apply_and_re_run_name_the_tools(self):
        self.stored("prod", PROD)

        text = self.prompt().text

        for tool in (
            "create_scope",
            "release",
            "recheck_readiness",
            "release_readiness",
            "job_status",
            "start_branch",
            "commit_changes",
        ):
            self.assertIn(f"`{tool}`", text)

    def test_nothing_to_fix_and_never_checked(self):
        self.stored("prod", [Check("aws.credentials", True, "ok")])

        self.assertIn("Nothing to fix", self.prompt().text)

        never = self.prompt("?stage=dev").text

        self.assertIn("re-run this prompt", never)
        self.assertNotIn("Nothing to fix", never)

    def test_json_when_asked(self):
        self.stored("prod", PROD)

        body = self.prompt(accept="application/json").json()

        self.assertEqual(list(body), ["markdown"])
        self.assertIn("## Goal", body["markdown"])

    def test_a_viewer_reads_it_and_an_unknown_release_or_app_is_404(self):
        self.stored("prod", PROD)
        self.role("viewer")

        self.assertEqual(self.prompt().status_code, 200)
        self.assertEqual(self.prompt(tag="v9.9.9").status_code, 404)
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/p1/apps/nope/releases/v1.2.3/readiness/prompt",
                headers=self.h(),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/apps/a1/releases/v1.2.3/readiness/prompt",
                headers=self.h(),
            ).status_code,
            404,
        )


@unittest.skipUnless(MCPServer, "mcp is not installed")
class ReadinessPromptToolsTest(ToolsExist, Case):
    def test_the_brief_names_only_registered_tools(self):
        from app.core.db.models import App, Project
        from app.services.releases import ReadinessPrompt, ReadinessRequests

        self.stored("prod", PROD)

        with self.app.state.db.session() as s:
            builder = ReadinessPrompt(s)
            rows = ReadinessRequests(self.app.state.db, None).of(
                s.get(App, "a1"), "v1.2.3"
            )
            builder.build(
                s.get(Project, "p1"), s.get(App, "a1"), "v1.2.3", rows, "prod"
            )

        self.assertIn("recheck_readiness", builder.tools)
        self.assertIn("job_status", builder.tools)
        self.assertToolsExist(builder.tools)

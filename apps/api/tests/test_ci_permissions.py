"""App › CI: who may point the app at a job and who may start it — a job that deploys, or a run off a work branch, needs app.release."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest import mock

from action_platform.core.context import RunRef
from tests.roles import RELEASERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1/ci"
FLOWS = (*RELEASERS, "developer")
ACTIONS = "action_platform.providers.ci.github_actions.CIGithubActions"


@unittest.skipUnless(TestClient, "fastapi is not installed")
class LinkCiTest(RoleCase):
    def test_changing_the_job_needs_app_release(self):
        self.register()

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.put(
                    BASE, json={"ci_host_id": None, "job": "ci.yml"}, headers=self.h()
                )

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.as_role("developer")
        res = self.client.put(
            BASE, json={"ci_host_id": None, "job": "deploy.yml"}, headers=self.h()
        )
        self.assertIn("app.release", res.json()["detail"])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class StartCiTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, SourceHost

        self.registry_id = self.register()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp_secret"),
                )
            )
            app = s.get(App, "a1")
            app.source_host_id = "h1"
            app.ci_job = "ci.yml"

    def targets(self, *targets: dict) -> None:
        from app.repositories.configuration.config_store import ConfigStore

        configs = ConfigStore(self.app.state.db)
        data = configs.get(self.registry_id) or {}
        configs.set(self.registry_id, {**data, "deploy": {"targets": list(targets)}})

    def open_pull(self, head: str, state: str = "open") -> None:
        from app.core.db.models import PullRequest

        at = datetime(2026, 11, 1, tzinfo=timezone.utc)

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id=f"pr-{head}-{state}",
                    app_id="a1",
                    number=len(head) + (0 if state == "open" else 100),
                    title="t",
                    url="https://github.com/acme/demo/pull/1",
                    head=head,
                    base="develop",
                    state=state,
                    created_at=at,
                    updated_at=at,
                    source="github",
                )
            )

    def start_on(self, ref: str):
        with (
            mock.patch(
                f"{ACTIONS}.start", return_value=RunRef(id="1", url=None)
            ) as start,
            mock.patch(f"{ACTIONS}.runs", return_value=[]),
        ):
            res = self.client.post(f"{BASE}/run", json={"ref": ref}, headers=self.h())

        return res, start

    def statuses(self, ref: str) -> dict[str, int]:
        found = {}

        for role in ROLES:
            self.as_role(role)
            found[role] = self.start_on(ref)[0].status_code

        return found

    def test_a_ci_job_on_a_work_branch_runs_for_every_role_with_app_flow(self):
        self.assertEqual(
            self.statuses("feature/12-login"),
            {r: self.expected(r, FLOWS, 202) for r in ROLES},
        )

    def test_a_job_a_deploy_target_runs_needs_app_release(self):
        self.targets(
            {
                "name": "pypi",
                "kind": "pypi",
                "run_by": "github_actions",
                "workflow": "ci.yml",
                "package": "demo",
            }
        )

        self.assertEqual(
            self.statuses("feature/12-login"),
            {r: self.expected(r, RELEASERS, 202) for r in ROLES},
        )

        self.as_role("developer")
        res, start = self.start_on("feature/12-login")
        self.assertIn("app.release", res.json()["detail"])
        start.assert_not_called()

    def test_the_link_says_when_the_job_deploys(self):
        self.assertFalse(
            self.client.get(BASE, headers=self.h()).json()["link"]["deploys"]
        )

        self.targets(
            {
                "name": "pypi",
                "kind": "pypi",
                "run_by": "github_actions",
                "workflow": ".github/workflows/ci.yml",
                "package": "demo",
            }
        )

        self.assertTrue(
            self.client.get(BASE, headers=self.h()).json()["link"]["deploys"]
        )

    def test_a_platform_target_or_another_workflow_does_not_make_the_job_deploy(self):
        self.targets(
            {"name": "lambda", "kind": "aws/lambda", "run_by": "platform"},
            {
                "name": "pypi",
                "kind": "pypi",
                "run_by": "github_actions",
                "workflow": "publish.yml",
                "package": "demo",
            },
        )

        self.as_role("developer")
        self.assertEqual(self.start_on("feature/12-login")[0].status_code, 202)

    def test_a_protected_branch_or_a_tag_needs_app_release(self):
        for ref in ("main", "develop", "v1.2.0", "release/1.2.0"):
            with self.subTest(ref=ref):
                self.assertEqual(
                    self.statuses(ref),
                    {r: self.expected(r, RELEASERS, 202) for r in ROLES},
                )

    def test_the_head_of_an_open_pull_request_runs_for_a_developer(self):
        self.open_pull("spike-login")
        self.open_pull("old-spike", state="closed")
        self.open_pull("main")
        self.as_role("developer")

        self.assertEqual(self.start_on("spike-login")[0].status_code, 202)
        self.assertEqual(self.start_on("old-spike")[0].status_code, 403)
        self.assertEqual(self.start_on("main")[0].status_code, 403)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class WholePipelineTest(RoleCase):
    def test_a_gitlab_deploy_target_makes_the_project_pipeline_deploy(self):
        from app.core.db.models import App, SourceHost
        from app.repositories.configuration.config_store import ConfigStore

        registry_id = self.register()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="GitLab",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("glpat"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

        configs = ConfigStore(self.app.state.db)
        configs.set(
            registry_id,
            {
                **(configs.get(registry_id) or {}),
                "deploy": {
                    "targets": [
                        {
                            "name": "npm",
                            "kind": "npm",
                            "run_by": "gitlab_ci",
                            "package": "demo",
                        }
                    ]
                },
            },
        )
        self.as_role("developer")

        with mock.patch(
            "action_platform.providers.ci.gitlab_ci.CIGitlab.start"
        ) as start:
            res = self.client.post(
                f"{BASE}/run", json={"ref": "feature/12-login"}, headers=self.h()
            )

        self.assertEqual(res.status_code, 403, res.text)
        start.assert_not_called()

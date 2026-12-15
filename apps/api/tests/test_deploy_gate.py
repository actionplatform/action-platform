"""The deploy gate in front of a scope: forcing past a blocked readiness takes project.manage and a reason; on a scope of criticality medium or above a deploy names a known release and waits for its readiness check."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest import mock

from action_platform.core.context import Check
from action_platform.core.scopes import ScopeSpec, shape_check
from app.services.jobs.kinds import Kind
from tests.roles import MANAGERS, ROLES, RoleCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeployGateCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.repositories.releases import ReleaseStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")

        with self.app.state.db.session() as s:
            self.release_id = ReleaseStore(s).ensure("a1", "v1.2.3", "git").id

    def deploy(self, stage: str = "prod", version: str | None = "1.2.3", **body):
        return self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"stage": stage, "version": version, "dry_run": False, **body},
            headers=self.h(),
        )

    def stored(self, stage: str, checks: list[Check], release_id: str | None = None):
        from app.core.db.models import Release
        from app.repositories.releases import ReadinessStore

        with self.app.state.db.session() as s:
            ReadinessStore(s).done(
                s.get(Release, release_id or self.release_id), stage, checks, "j1"
            )

    def readiness_jobs(self) -> list[str]:
        from sqlalchemy import select

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            return [
                j.dedupe_key
                for j in s.scalars(select(Job).where(Job.kind == Kind.READINESS))
            ]

    def deploy_jobs(self) -> list[dict]:
        from sqlalchemy import select

        from app.core.db.models import Job
        from app.services.jobs import JobQueue

        with self.app.state.db.session() as s:
            return [
                JobQueue.view(j)
                for j in s.scalars(select(Job).where(Job.kind == Kind.DEPLOY))
            ]

    def clear_deploys(self) -> None:
        from sqlalchemy import delete

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            s.execute(delete(Job).where(Job.kind == Kind.DEPLOY))


class ForceTest(DeployGateCase):
    def setUp(self):
        super().setUp()
        self.stored(
            "prod", [Check("aws.permissions", False, "may not lambda:GetLayerVersion")]
        )

    def test_forcing_past_a_blocked_readiness_needs_project_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(force=True, reason="known false positive")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 202), res.text
                )

        self.as_role("deployer")
        res = self.deploy(force=True, reason="known false positive")
        self.assertIn("project.manage", res.text)
        self.assertEqual(self.deploy().status_code, 409)

    def test_a_forced_deploy_names_its_reason(self):
        self.as_role("maintainer")

        for reason in (None, "", "   "):
            with self.subTest(reason=reason):
                res = self.deploy(force=True, reason=reason)

                self.assertEqual(res.status_code, 400, res.text)
                self.assertIn("reason", res.json()["detail"])

    def test_the_reason_is_kept_on_the_job_and_the_deployment(self):
        from app.core.db.models import App
        from app.repositories.configuration.config_store import ConfigStore
        from app.services.deployments.records import DeploymentRecords

        self.as_role("maintainer")
        res = self.deploy(force=True, reason="  hotfix for the outage  ")
        self.assertEqual(res.status_code, 202, res.text)

        job = self.client.get(f"/api/v1/jobs/{res.json()['job']}", headers=self.h())
        self.assertEqual(job.json()["force_reason"], "hotfix for the outage")

        configs = ConfigStore(self.app.state.db)
        configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "lambda", "kind": "aws/lambda"}]},
            },
        )

        with self.app.state.db.session() as s:
            DeploymentRecords(
                s, self.app.state.sealer, force_reason="hotfix for the outage"
            ).record_start(
                s.get(App, "a1"),
                configs.config_of(self.registry_id),
                "prod",
                "1.2.3",
                res.json()["job"],
                "Ana",
                datetime.now(timezone.utc),
            )

        rows = self.client.get(
            "/api/v1/projects/p1/apps/a1/deployments", headers=self.h()
        ).json()["deployments"]
        self.assertEqual(
            [(r["stage"], r["force_reason"]) for r in rows],
            [("prod", "hotfix for the outage")],
        )

    def test_an_unforced_deploy_carries_no_reason(self):
        self.stored("prod", [Check("aws.permissions", True, "ok")])
        res = self.deploy(reason="ignored")

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(
            [j["force_reason"] for j in self.deploy_jobs()],
            [None],
        )


class SkipGateTest(DeployGateCase):
    def setUp(self):
        super().setUp()
        self.stored("prod", [Check("aws.permissions", True, "ok")])

    def test_skipping_a_gate_needs_project_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.clear_deploys()
                self.as_role(role)
                res = self.deploy(skip_gates=["integration"], reason="partner API down")

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 202), res.text
                )

        self.as_role("deployer")
        res = self.deploy(skip_gates=["integration"], reason="partner API down")

        self.assertIn("skipping a gate", res.text)
        self.assertIn("project.manage", res.text)

    def test_skipping_a_gate_names_its_reason(self):
        self.as_role("maintainer")

        for reason in (None, "", "   "):
            with self.subTest(reason=reason):
                res = self.deploy(skip_gates=["integration"], reason=reason)

                self.assertEqual(res.status_code, 400, res.text)
                self.assertIn("reason", res.json()["detail"])

    def test_the_skipped_gates_and_the_reason_are_kept_on_the_job_and_the_deployment(
        self,
    ):
        from app.core.db.models import App
        from app.repositories.configuration.config_store import ConfigStore
        from app.services.deployments.records import DeploymentRecords

        self.as_role("maintainer")
        res = self.deploy(skip_gates=["integration"], reason="  partner API down  ")

        self.assertEqual(res.status_code, 202, res.text)

        job = self.client.get(
            f"/api/v1/jobs/{res.json()['job']}", headers=self.h()
        ).json()

        self.assertEqual(job["force_reason"], "partner API down")
        self.assertEqual(job["skipped_gates"], ["integration"])

        configs = ConfigStore(self.app.state.db)
        configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "lambda", "kind": "aws/lambda"}]},
            },
        )

        with self.app.state.db.session() as s:
            DeploymentRecords(
                s,
                self.app.state.sealer,
                force_reason="partner API down",
                skipped_gates=["integration"],
            ).record_start(
                s.get(App, "a1"),
                configs.config_of(self.registry_id),
                "prod",
                "1.2.3",
                res.json()["job"],
                "Ana",
                datetime.now(timezone.utc),
            )

        rows = self.client.get(
            "/api/v1/projects/p1/apps/a1/deployments", headers=self.h()
        ).json()["deployments"]

        self.assertEqual(
            [(r["force_reason"], r["skipped_gates"]) for r in rows],
            [("partner API down", ["integration"])],
        )


class GuardedScopeTest(DeployGateCase):
    def critical(self) -> None:
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            s.get(Scope, "scope-prod").criticality = "critical"

    def test_an_unchecked_release_is_checked_before_it_reaches_a_critical_scope(self):
        from app.repositories.releases import ReleaseStore

        self.critical()

        with self.app.state.db.session() as s:
            rc = ReleaseStore(s).ensure("a1", "v1.3.0-rc.1", "git").id

        first = self.deploy(version="1.3.0-rc.1")

        self.assertEqual(first.status_code, 409, first.text)
        self.assertEqual(first.json()["detail"]["code"], "readiness_pending")
        self.assertEqual(self.readiness_jobs(), ["readiness:v1.3.0-rc.1:prod"])
        self.assertEqual(self.deploy(version="1.3.0-rc.1").status_code, 409)
        self.assertEqual(self.readiness_jobs(), ["readiness:v1.3.0-rc.1:prod"])

        self.stored(
            "prod",
            [
                shape_check(
                    ScopeSpec("prod", "web", "critical"), "v1.3.0-rc.1", "candidate"
                )
            ],
            rc,
        )
        refused = self.deploy(version="1.3.0-rc.1")

        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertIn("scope.release-shape", refused.json()["detail"])
        self.assertEqual(self.deploy_jobs(), [])

    def test_the_worker_check_that_passes_lets_the_deploy_through(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.releases.readiness import ReadinessService

        self.assertEqual(self.deploy().json()["detail"]["code"], "readiness_pending")

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        with mock.patch.object(
            ReadinessService,
            "check",
            return_value=[Check("aws.credentials", True, "ok")],
        ):
            handlers.readiness(
                {
                    "path": f"apps/{self.registry_id}/readiness",
                    "method": "POST",
                    "body": {"tag": "v1.2.3", "stage": "prod"},
                    "registry_id": self.registry_id,
                    "organization_id": self.org["id"],
                    "app_id": "a1",
                    "job_id": "j9",
                    "user_id": self.user_id,
                }
            )

        self.assertEqual(self.deploy().status_code, 202)

    def test_a_low_scope_still_takes_an_unchecked_release(self):
        res = self.deploy(stage="dev")

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.readiness_jobs(), ["readiness:v1.2.3:dev"])

    def test_a_deploy_to_a_guarded_scope_names_a_known_release(self):
        missing = self.deploy(version=None)
        unknown = self.deploy(version="9.9.9")

        self.assertEqual(missing.status_code, 400, missing.text)
        self.assertIn("names the release", missing.json()["detail"])
        self.assertEqual(unknown.status_code, 409, unknown.text)
        self.assertIn("sync the app", unknown.json()["detail"])

    def test_a_component_release_is_named_by_its_version(self):
        from app.repositories.releases import ReleaseStore

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "api/v0.98.1", "git")

        res = self.deploy(stage="dev", version="0.98.1")

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.readiness_jobs(), ["readiness:api/v0.98.1:dev"])

    def test_a_component_release_is_named_by_its_tag(self):
        from app.repositories.releases import ReleaseStore

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "api/v0.98.1", "git")

        res = self.deploy(stage="dev", version="api/v0.98.1")

        self.assertEqual(res.status_code, 202, res.text)

    def test_a_version_shared_by_two_components_is_ambiguous(self):
        from app.repositories.releases import ReleaseStore

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "api/v0.98.1", "git")
            ReleaseStore(s).ensure("a1", "web/v0.98.1", "git")

        res = self.deploy(stage="dev", version="0.98.1")

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("more than one component", res.json()["detail"])

    def test_a_dry_run_to_a_guarded_scope_waits_for_the_check_too(self):
        res = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"stage": "prod", "version": "1.2.3", "dry_run": True},
            headers=self.h(),
        )

        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(self.readiness_jobs(), ["readiness:v1.2.3:prod"])


class RefusedDeployTest(DeployGateCase):
    def test_a_deploy_refused_before_it_ran_leaves_no_row(self):
        from app.core.db.models import App
        from app.repositories.configuration.config_store import ConfigStore
        from app.services.deployments.records import DeploymentRecords

        configs = ConfigStore(self.app.state.db)
        configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "lambda", "kind": "aws/lambda"}]},
            },
        )

        with self.app.state.db.session() as s:
            records = DeploymentRecords(s, self.app.state.sealer)
            records.record_start(
                s.get(App, "a1"),
                configs.config_of(self.registry_id),
                "prod",
                "1.2.3",
                "job-1",
                "Ana",
                datetime.now(timezone.utc),
            )
            records.discard_start(s.get(App, "a1"), "job-1")

        rows = self.client.get(
            "/api/v1/projects/p1/apps/a1/deployments", headers=self.h()
        ).json()["deployments"]

        self.assertEqual(rows, [])

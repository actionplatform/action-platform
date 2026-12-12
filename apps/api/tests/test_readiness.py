from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.context import Check
from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ReadinessTest(GateCase):
    def setUp(self):
        super().setUp()
        self.registry_id = self.register()
        self.base = "/api/v1/projects/p1/apps/a1"

        with self.app.state.db.session() as s:
            from app.repositories.releases import ReleaseStore

            self.release_id = ReleaseStore(s).ensure("a1", "v1.2.3", "git").id

    def stored(self, stage: str, checks: list[Check]) -> None:
        from app.core.db.models import Release
        from app.repositories.releases import ReadinessStore

        with self.app.state.db.session() as s:
            ReadinessStore(s).done(s.get(Release, self.release_id), stage, checks, "j1")

    def test_the_release_page_carries_a_verdict_per_stage(self):
        self.scopes("dev", "prod")
        self.stored("dev", [Check("aws.credentials", True, "ok")])
        self.stored(
            "prod",
            [
                Check("aws.permissions", False, "may not lambda:GetLayerVersion"),
                Check("lockfile.pyproject.toml", False, "none", severity="warning"),
            ],
        )

        with self.app.state.db.session() as s:
            from app.core.db.models import Release
            from app.repositories.releases import ReadinessStore

            ReadinessStore(s).queued(s.get(Release, self.release_id), "prod", "j2")

        page = self.client.get(f"{self.base}/releases", headers=self.h()).json()

        self.assertEqual(
            page["items"][0]["readiness"], {"dev": "ok", "prod": "pending"}
        )

    def test_a_warning_alone_keeps_the_release_deployable(self):
        self.stored(
            "prod",
            [Check("lockfile.pyproject.toml", False, "none", severity="warning")],
        )

        rows = self.client.get(
            f"{self.base}/releases/v1.2.3/readiness", headers=self.h()
        ).json()

        self.assertEqual((rows[0]["stage"], rows[0]["verdict"]), ("prod", "ok"))
        self.assertEqual(rows[0]["checks"][0]["severity"], "warning")

    def test_a_blocked_release_refuses_the_deploy_unless_forced(self):
        self.scopes("dev", "prod")
        self.stored(
            "prod", [Check("aws.permissions", False, "may not lambda:GetLayerVersion")]
        )
        headers = self.h()

        refused = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"stage": "prod", "version": "1.2.3", "dry_run": False},
            headers=headers,
        )
        dev = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"stage": "dev", "version": "1.2.3", "dry_run": False},
            headers=headers,
        )
        forced = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={
                "stage": "prod",
                "version": "1.2.3",
                "dry_run": False,
                "force": True,
                "reason": "known false positive",
            },
            headers=headers,
        )

        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertIn("not deployable to prod", refused.json()["detail"])
        self.assertIn("lambda:GetLayerVersion", refused.json()["detail"])
        self.assertEqual(dev.status_code, 202, dev.text)
        self.assertEqual(forced.status_code, 202, forced.text)

    def test_a_deploy_of_a_release_never_checked_there_queues_its_check(self):
        from sqlalchemy import select

        from app.core.db.models import Job

        self.scopes("dev", "prod")
        self.stored("prod", [Check("aws.credentials", True, "ok")])

        for stage, dry_run in (("dev", True), ("dev", False), ("prod", False)):
            res = self.client.post(
                f"/api/v1/apps/{self.registry_id}/deploy",
                json={"stage": stage, "version": "1.2.3", "dry_run": dry_run},
                headers=self.h(),
            )
            self.assertEqual(res.status_code != 202, dry_run, res.text)

        with self.app.state.db.session() as s:
            jobs = list(s.scalars(select(Job).where(Job.kind == Kind.READINESS)))

        self.assertEqual([j.dedupe_key for j in jobs], ["readiness:v1.2.3:dev"])
        rows = self.client.get(
            f"{self.base}/releases/v1.2.3/readiness", headers=self.h()
        ).json()
        self.assertEqual(
            {r["stage"]: r["verdict"] for r in rows}, {"dev": "pending", "prod": "ok"}
        )

    def test_asking_for_a_check_queues_one_job_per_stage(self):
        from sqlalchemy import select

        from app.core.db.models import Job

        self.scopes("dev", "prod")

        res = self.client.post(
            f"{self.base}/releases/v1.2.3/readiness", json={}, headers=self.h()
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(len(res.json()["jobs"]), 2)
        self.assertEqual(
            [(r["stage"], r["verdict"]) for r in res.json()["readiness"]],
            [("dev", "pending"), ("prod", "pending")],
        )

        with self.app.state.db.session() as s:
            jobs = list(s.scalars(select(Job).where(Job.kind == Kind.READINESS)))

        self.assertEqual(
            sorted(j.dedupe_key for j in jobs),
            ["readiness:v1.2.3:dev", "readiness:v1.2.3:prod"],
        )

        again = self.client.post(
            f"{self.base}/releases/v1.2.3/readiness",
            json={"stage": "prod"},
            headers=self.h(),
        )

        self.assertEqual(
            again.json()["jobs"][0],
            next(j.id for j in jobs if j.dedupe_key.endswith("prod")),
        )

    def test_the_worker_stores_the_checks_it_ran(self):
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.releases.readiness import ReadinessService

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())
        payload = {
            "path": f"apps/{self.registry_id}/readiness",
            "method": "POST",
            "body": {"tag": "v1.2.3", "stage": "prod"},
            "registry_id": self.registry_id,
            "organization_id": self.org["id"],
            "app_id": "a1",
            "job_id": "j9",
            "user_id": self.user_id,
        }

        with mock.patch.object(
            ReadinessService,
            "check",
            return_value=[Check("deploy.targets", False, "none", level="static")],
        ):
            result = handlers.readiness(payload)

        self.assertFalse(result["ok"])

        rows = self.client.get(
            f"{self.base}/releases/v1.2.3/readiness", headers=self.h()
        ).json()

        self.assertEqual(
            (rows[0]["stage"], rows[0]["verdict"], rows[0]["job_id"]),
            ("prod", "blocked", "j9"),
        )
        self.assertEqual(rows[0]["checks"][0]["id"], "deploy.targets")

    def readiness_payload(self, attempt: int) -> dict:
        return {
            "path": f"apps/{self.registry_id}/readiness",
            "method": "POST",
            "body": {"tag": "v1.2.3", "stage": "prod"},
            "registry_id": self.registry_id,
            "organization_id": self.org["id"],
            "app_id": "a1",
            "job_id": "j9",
            "attempt": attempt,
            "user_id": self.user_id,
        }

    def verdict_after(self, error: Exception, attempt: int) -> str:
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.releases.readiness import ReadinessService

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())

        with (
            mock.patch.object(ReadinessService, "check", side_effect=error),
            self.assertRaises(type(error)),
        ):
            handlers.readiness(self.readiness_payload(attempt))

        rows = self.client.get(
            f"{self.base}/releases/v1.2.3/readiness", headers=self.h()
        ).json()

        return rows[0]["verdict"]

    def test_an_error_the_worker_retries_leaves_the_readiness_pending(self):
        import subprocess

        error = subprocess.CalledProcessError(128, ["git", "checkout"])

        self.assertEqual(self.verdict_after(error, 1), "pending")

    def test_the_last_attempt_stores_the_error_as_blocking(self):
        import subprocess

        from app.services.jobs import MAX_ATTEMPTS

        error = subprocess.CalledProcessError(128, ["git", "checkout"])

        self.assertEqual(self.verdict_after(error, MAX_ATTEMPTS), "blocked")

    def test_a_refusal_blocks_at_once(self):
        from action_platform.core.exception import ActionPlatformError

        self.assertEqual(
            self.verdict_after(ActionPlatformError("no targets"), 1), "blocked"
        )

    def test_a_missing_ci_runner_blocks_with_its_fix(self):
        from action_platform.core.exception import ConfigError
        from action_platform.providers.ci import missing_runner
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())
        error = ConfigError(missing_runner("nocirunner") or "")

        with (
            mock.patch.object(JobHandlers, "_ci_runners", side_effect=error),
            self.assertRaises(ConfigError),
        ):
            handlers.readiness(self.readiness_payload(1))

        rows = self.client.get(
            f"{self.base}/releases/v1.2.3/readiness", headers=self.h()
        ).json()

        self.assertEqual(rows[0]["verdict"], "blocked")
        self.assertIn("install apx-nocirunner", rows[0]["checks"][0]["detail"])

    def test_a_release_cut_here_queues_its_readiness(self):
        self.scopes("dev", "prod")
        from sqlalchemy import select

        from app.core.db.models import Job
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.releases import ReleasesService

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())
        payload = {
            "path": f"apps/{self.registry_id}/release",
            "method": "POST",
            "body": {"level": "minor", "dry_run": False},
            "registry_id": self.registry_id,
            "organization_id": self.org["id"],
            "app_id": "a1",
            "job_id": "j1",
            "user_id": self.user_id,
        }

        with (
            mock.patch.object(
                ReleasesService,
                "release",
                return_value={"current": "1.2.3", "next": "1.3.0", "changelog": ""},
            ),
            mock.patch.object(JobHandlers, "import_activity", return_value={}),
            mock.patch.object(JobHandlers, "_snapshot"),
        ):
            handlers.release(payload)

        with self.app.state.db.session() as s:
            keys = sorted(
                j.dedupe_key
                for j in s.scalars(select(Job).where(Job.kind == Kind.READINESS))
            )

        self.assertEqual(keys, ["readiness:v1.3.0:dev", "readiness:v1.3.0:prod"])

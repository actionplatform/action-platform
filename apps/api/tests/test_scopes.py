from __future__ import annotations

import unittest
from unittest import mock

from app.services.jobs.kinds import Kind
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ScopesTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"target": "aws/lambda", "region": "us-east-1"},
            },
        )
        self.base = "/api/v1/projects/p1/apps/a1/scopes"

    def test_an_app_starts_with_no_scopes(self):
        body = self.client.get(self.base, headers=self.h()).json()

        self.assertEqual(body["items"], [])
        self.assertEqual(
            body["criticalities"], ["test", "low", "medium", "high", "critical"]
        )

    def scope(self, name: str, criticality: str) -> None:
        res = self.client.post(
            self.base, json={"name": name, "criticality": criticality}, headers=self.h()
        )
        assert res.status_code == 201, res.text

    def test_create_update_delete(self):
        self.scope("dev", "test")
        self.scope("prod", "high")
        created = self.client.post(
            self.base,
            json={"name": "staging", "kind": "web", "criticality": "low"},
            headers=self.h(),
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(
            [s["name"] for s in created.json()["items"]], ["dev", "prod", "staging"]
        )

        twice = self.client.post(self.base, json={"name": "staging"}, headers=self.h())
        self.assertEqual(twice.status_code, 409)

        bad = self.client.post(
            self.base, json={"name": "qa", "criticality": "urgent"}, headers=self.h()
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("criticality", bad.json()["detail"])

        updated = self.client.put(
            f"{self.base}/staging",
            json={"kind": "job", "criticality": "medium"},
            headers=self.h(),
        )
        row = next(s for s in updated.json()["items"] if s["name"] == "staging")
        self.assertEqual((row["kind"], row["criticality"]), ("job", "medium"))

        gone = self.client.delete(f"{self.base}/staging", headers=self.h())
        self.assertEqual(gone.status_code, 204, gone.text)
        listed = self.client.get(self.base, headers=self.h()).json()["items"]
        self.assertEqual([s["name"] for s in listed], ["dev", "prod"])

        self.client.delete(f"{self.base}/dev", headers=self.h())
        none_left = self.client.delete(f"{self.base}/prod", headers=self.h())
        self.assertEqual(none_left.status_code, 204, none_left.text)
        self.assertEqual(
            self.client.get(self.base, headers=self.h()).json()["items"], []
        )

        missing = self.client.delete(f"{self.base}/staging", headers=self.h())
        self.assertEqual(missing.status_code, 404)

    def test_a_scope_without_kind_takes_the_kind_of_the_project_type(self):
        from app.repositories.configuration.config_store import ConfigStore

        ConfigStore(self.app.state.db).set(
            self.registry_id, {"project": {"name": "demo", "type": "desktop"}}
        )

        self.assertEqual(
            self.client.get(self.base, headers=self.h()).json()["default_kind"],
            "library",
        )

        self.scope("releases", "low")
        created = self.client.post(
            self.base,
            json={"name": "web", "kind": "web", "criticality": "low"},
            headers=self.h(),
        ).json()["items"]
        kinds = {s["name"]: s["kind"] for s in created}
        self.assertEqual(kinds, {"releases": "library", "web": "web"})

        updated = self.client.put(
            f"{self.base}/releases", json={"criticality": "high"}, headers=self.h()
        ).json()["items"]
        row = next(s for s in updated if s["name"] == "releases")
        self.assertEqual((row["kind"], row["criticality"]), ("library", "high"))

    def test_an_app_without_a_type_defaults_to_web(self):
        self.assertEqual(
            self.client.get(self.base, headers=self.h()).json()["default_kind"], "web"
        )

    def test_a_deploy_needs_an_existing_scope_and_scope_is_an_alias_of_stage(self):
        self.scope("prod", "high")
        headers = self.h()

        unknown = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"scope": "qa", "version": "1.2.3", "dry_run": False},
            headers=headers,
        )
        self.assertEqual(unknown.status_code, 400, unknown.text)
        self.assertIn("no scope 'qa'", unknown.json()["detail"])

        ok = self.client.post(
            f"/api/v1/apps/{self.registry_id}/deploy",
            json={"scope": "prod", "version": "1.2.3", "dry_run": False},
            headers=headers,
        )
        self.assertEqual(ok.status_code, 202, ok.text)

        import json

        from app.core.db.models import Job

        with self.app.state.db.session() as s:
            payload = json.loads(s.get(Job, ok.json()["job"]).payload)

        self.assertEqual(payload["body"]["stage"], "prod")
        self.assertNotIn("scope", payload["body"])

    def test_a_release_cut_here_gets_its_shape_and_readiness_per_scope(self):
        from sqlalchemy import select

        from app.core.db.models import Job, Release
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers
        from app.services.releases import ReleasesService

        self.scope("dev", "test")
        self.scope("prod", "high")
        self.scope("staging", "low")
        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())
        payload = {
            "path": f"apps/{self.registry_id}/release",
            "method": "POST",
            "body": {"level": "patch", "dry_run": False, "branch": "hotfix/9-login"},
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
                return_value={"current": "1.2.3", "next": "1.2.4", "changelog": ""},
            ),
            mock.patch.object(JobHandlers, "import_activity", return_value={}),
            mock.patch.object(JobHandlers, "_snapshot"),
        ):
            handlers.release(payload)

        with self.app.state.db.session() as s:
            release = s.scalar(select(Release).where(Release.tag == "v1.2.4"))
            keys = sorted(
                j.dedupe_key
                for j in s.scalars(select(Job).where(Job.kind == Kind.READINESS))
            )

        self.assertEqual(release.shape, "hotfix")
        self.assertEqual(
            keys,
            [
                "readiness:v1.2.4:dev",
                "readiness:v1.2.4:prod",
                "readiness:v1.2.4:staging",
            ],
        )

    def test_readiness_carries_the_scope_shape_check(self):
        from action_platform.testing.fixtures import git
        from app.core.db.models import Release
        from app.repositories.releases import ReleaseStore
        from app.repositories.workspace.source import get_registry
        from app.services.jobs.handlers import JobHandlers

        git(self.repo, "tag", "v1.3.0-rc.1")
        self.client.post(
            f"/api/v1/apps/{self.registry_id}/sync", json={}, headers=self.h()
        )
        self.scope("prod", "high")

        with self.app.state.db.session() as s:
            ReleaseStore(s).ensure("a1", "v1.3.0-rc.1", "git")

        handlers = JobHandlers(self.app.state.db, self.app.state.sealer, get_registry())
        payload = {
            "path": f"apps/{self.registry_id}/readiness",
            "method": "POST",
            "body": {"tag": "v1.3.0-rc.1", "stage": "prod"},
            "registry_id": self.registry_id,
            "organization_id": self.org["id"],
            "app_id": "a1",
            "job_id": "j2",
            "user_id": self.user_id,
        }

        result = handlers.readiness(payload)
        checks = {c["id"]: c for c in result["checks"]}

        self.assertFalse(result["ok"])
        self.assertFalse(checks["scope.release-shape"]["ok"])
        self.assertIn("candidate", checks["scope.release-shape"]["detail"])
        self.assertEqual(checks["deploy.stage"]["detail"], "prod · web · high")

        with self.app.state.db.session() as s:
            self.assertEqual(
                s.scalar(
                    __import__("sqlalchemy")
                    .select(Release)
                    .where(Release.tag == "v1.3.0-rc.1")
                ).shape,
                "candidate",
            )

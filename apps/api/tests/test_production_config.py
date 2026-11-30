"""Scopes, deploy targets and the runtime decide what the next deploy runs and where: changing them on a scope of criticality medium or above takes the trust of deploying."""

from __future__ import annotations

import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from action_platform.core.scaffold.catalog import Matrix
from tests.roles import MANAGERS, RELEASERS, ROLES, RoleCase
from tests.test_change_runs import ChangeRunCase
from tests.test_runtime import RUNTIME, Head, Lambda

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

APP = "/api/v1/projects/p1/apps/a1"
CONFIGURERS = (*RELEASERS, "developer")


def target(name: str, *stages: str) -> dict:
    return {
        "name": name,
        "kind": "pypi",
        "run_by": "github_actions",
        "workflow": f"{name}.yml",
        "package": "demo",
        "stages": list(stages),
    }


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ScopePermissionsTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.scopes("dev", "prod")

    def reset(self, name: str = "prod", criticality: str = "high") -> None:
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            row = s.get(Scope, f"scope-{name}")

            if row is None:
                s.add(
                    Scope(
                        id=f"scope-{name}",
                        app_id="a1",
                        name=name,
                        kind="web",
                        criticality=criticality,
                    )
                )
            else:
                row.kind = "web"
                row.criticality = criticality

    def test_creating_a_scope_needs_project_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.post(
                    f"{APP}/scopes",
                    json={"name": f"s-{role}", "criticality": "low"},
                    headers=self.h(),
                )

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 201), res.text
                )

    def test_deleting_a_scope_needs_project_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset("qa", "low")
                self.as_role(role)
                res = self.client.delete(f"{APP}/scopes/qa", headers=self.h())

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS, 204), res.text
                )

    def test_changing_the_criticality_needs_project_manage(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.client.put(
                    f"{APP}/scopes/prod",
                    json={"kind": "web", "criticality": "low"},
                    headers=self.h(),
                )

                self.assertEqual(
                    res.status_code, self.expected(role, MANAGERS), res.text
                )

        self.reset()
        self.as_role("deployer")
        res = self.client.put(
            f"{APP}/scopes/prod", json={"kind": "web"}, headers=self.h()
        )
        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("project.manage", res.json()["detail"])

    def test_other_scope_edits_need_app_release(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.client.put(
                    f"{APP}/scopes/prod",
                    json={"kind": "job", "criticality": "high"},
                    headers=self.h(),
                )

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TargetPermissionsTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.configs = ConfigStore(self.app.state.db)
        patcher = mock.patch(
            "app.services.deploy_targets.service.TemplateRepos.resolve",
            return_value=(Path(self.tmp_path), Matrix(clouds=[])),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.reset()

    def reset(self) -> None:
        self.configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {
                    "targets": [target("live", "prod"), target("preview", "dev")]
                },
            },
        )

    def put(self, name: str, *stages: str):
        return self.client.put(
            f"{APP}/deploy-targets/{name}",
            json={
                "name": name,
                "kind": "pypi",
                "run_by": "github_actions",
                "workflow": f"{name}.yml",
                "stages": list(stages),
                "options": {"package": "demo2"},
            },
            headers=self.h(),
        )

    def test_the_list_says_which_targets_serve_production(self):
        body = self.client.get(f"{APP}/deploy-targets", headers=self.h()).json()

        self.assertEqual(body["guarded_scopes"], ["prod"])
        self.assertEqual(
            {t["name"]: t["guarded"] for t in body["targets"]},
            {"live": True, "preview": False},
        )

    def test_editing_a_target_of_a_production_scope_needs_app_release(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.put("live", "prod")

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.reset()
        self.as_role("developer")
        res = self.put("live", "prod")
        self.assertIn("prod", res.json()["detail"])
        self.assertIn("app.release", res.json()["detail"])

    def test_a_target_off_production_stays_editable_with_app_configure(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.put("preview", "dev").status_code,
                    self.expected(role, CONFIGURERS),
                )

    def test_moving_a_target_onto_production_needs_app_release(self):
        self.as_role("developer")

        self.assertEqual(self.put("preview", "dev", "prod").status_code, 403)
        self.assertEqual(self.put("preview").status_code, 403)
        self.as_role("deployer")
        self.assertEqual(self.put("preview").status_code, 200)

    def test_adding_a_target_follows_the_scopes_it_serves(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                prod = self.client.post(
                    f"{APP}/deploy-targets",
                    json={**target(f"p-{role}", "prod"), "options": {"package": "x"}},
                    headers=self.h(),
                )
                dev = self.client.post(
                    f"{APP}/deploy-targets",
                    json={**target(f"d-{role}", "dev"), "options": {"package": "x"}},
                    headers=self.h(),
                )

                self.assertEqual(
                    prod.status_code, self.expected(role, RELEASERS, 201), prod.text
                )
                self.assertEqual(
                    dev.status_code, self.expected(role, CONFIGURERS, 201), dev.text
                )

        self.as_role("developer")
        every = self.client.post(
            f"{APP}/deploy-targets",
            json={**target("every"), "options": {"package": "x"}},
            headers=self.h(),
        )
        self.assertEqual(every.status_code, 403, every.text)

    def test_removing_a_target_of_a_production_scope_needs_app_release(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                live = self.client.delete(
                    f"{APP}/deploy-targets/live", headers=self.h()
                )
                preview = self.client.delete(
                    f"{APP}/deploy-targets/preview", headers=self.h()
                )

                self.assertEqual(
                    live.status_code, self.expected(role, RELEASERS, 204), live.text
                )
                self.assertEqual(
                    preview.status_code,
                    self.expected(role, CONFIGURERS, 204),
                    preview.text,
                )

    def test_applying_the_overlay_of_a_production_target_needs_app_release(self):
        self.as_role("developer")
        res = self.client.put(f"{APP}/deploy-targets/live/overlay", headers=self.h())

        self.assertEqual(res.status_code, 403, res.text)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RuntimePermissionsTest(RoleCase, ChangeRunCase):
    def setUp(self):
        super().setUp()

        class Files:
            def __init__(self, registry, credentials) -> None:
                pass

            @contextmanager
            def at_head(self, id):
                yield Head({".python-version": "3.13\n"})

        for patcher in (
            mock.patch(
                "app.services.deploy_targets.runtime.provided",
                return_value={"aws/lambda": Lambda},
            ),
            mock.patch("app.services.deploy_targets.runtime.ReleaseFiles", Files),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        self.configure(language="python", runtime="python3.12")

    def stages(self, *stages: str) -> None:
        self.configs.set(
            self.registry_id,
            {
                "project": self.project,
                "source_host": {"kind": "github", "repo": "acme/demo"},
                "deploy": {
                    "targets": [
                        {
                            "name": "aws/lambda",
                            "kind": "aws/lambda",
                            "stages": list(stages),
                        }
                    ]
                },
            },
        )

    def change(self):
        return self.client.post(
            RUNTIME, json={"runtime": "python3.13", "mode": "manual"}, headers=self.h()
        )

    def test_the_view_names_the_targets_that_serve_production(self):
        found = self.client.get(RUNTIME, headers=self.h()).json()

        self.assertEqual(found["guarded_targets"], ["aws/lambda"])

    def test_changing_the_runtime_of_a_production_target_needs_app_release(self):
        started = 0

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.change()
                started += res.status_code == 202

                if role in RELEASERS:
                    self.assertIn(res.status_code, (202, 409), res.text)
                else:
                    self.assertEqual(res.status_code, self.expected(role, ()), res.text)

        self.assertEqual(started, 1)

    def test_a_target_off_production_lets_a_developer_change_the_runtime(self):
        self.stages("dev")
        self.as_role("developer")

        self.assertEqual(self.change().status_code, 202)

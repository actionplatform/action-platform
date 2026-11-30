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


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ManifestPermissionsTest(RoleCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.configs = ConfigStore(self.app.state.db)
        self.reset()

    def config(self, **changes) -> dict:
        return {
            "project": {"name": "demo", "runtime": "python3.12"},
            "deploy": {"targets": [target("live", "prod"), target("preview", "dev")]},
            **changes,
        }

    def reset(self) -> None:
        self.configs.set(self.registry_id, self.config())

    def write(self, data: dict):
        from action_platform.core.manifest.manifest import dump_toml

        return self.client.put(
            f"{APP}/manifest", json={"content": dump_toml(data)}, headers=self.h()
        )

    def targets(self, *targets: dict) -> dict:
        return self.config(deploy={"targets": list(targets)})

    def test_editing_a_target_of_a_production_scope_needs_app_release(self):
        edited = {**target("live", "prod"), "workflow": "other.yml"}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.write(self.targets(edited, target("preview", "dev")))

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.reset()
        self.as_role("developer")
        res = self.write(self.targets(edited, target("preview", "dev")))
        self.assertIn("prod", res.json()["detail"])
        self.assertIn("app.release", res.json()["detail"])
        self.assertEqual(
            self.configs.get(self.registry_id)["deploy"]["targets"][0]["workflow"],
            "live.yml",
        )

    def test_a_target_off_production_stays_editable_with_app_configure(self):
        edited = {**target("preview", "dev"), "workflow": "other.yml"}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.write(self.targets(target("live", "prod"), edited))

                self.assertEqual(
                    res.status_code, self.expected(role, CONFIGURERS), res.text
                )

    def test_moving_a_target_onto_production_needs_app_release(self):
        self.as_role("developer")
        live = target("live", "prod")

        self.assertEqual(
            self.write(
                self.targets(live, target("preview", "dev", "prod"))
            ).status_code,
            403,
        )
        self.assertEqual(
            self.write(self.targets(live, target("preview"))).status_code, 403
        )
        self.assertEqual(
            self.write(
                self.targets(live, target("preview", "dev"), target("new"))
            ).status_code,
            403,
        )
        self.as_role("deployer")
        self.assertEqual(
            self.write(self.targets(live, target("preview"))).status_code, 200
        )

    def test_removing_a_target_of_a_production_scope_needs_app_release(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.write(self.targets(target("preview", "dev")))

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.reset()
        self.as_role("developer")
        self.assertEqual(self.write(self.config(deploy={})).status_code, 403)
        self.assertEqual(
            self.write(self.targets(target("live", "prod"))).status_code, 200
        )

    def test_changing_the_runtime_with_a_production_target_needs_app_release(self):
        runtime = {"name": "demo", "runtime": "python3.13"}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.write(self.config(project=runtime))

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.configs.set(self.registry_id, self.targets(target("preview", "dev")))
        self.as_role("developer")
        self.assertEqual(
            self.write(
                {**self.targets(target("preview", "dev")), "project": runtime}
            ).status_code,
            200,
        )

    def test_other_tables_stay_editable_with_app_configure(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.write(self.config(release={"tag_prefix": "v"}))

                self.assertEqual(
                    res.status_code, self.expected(role, CONFIGURERS), res.text
                )

    def test_scopes_in_the_manifest_change_no_scope(self):
        from app.core.db.models import Scope

        self.as_role("developer")
        res = self.write(
            self.config(
                scopes=[
                    {"name": "prod", "kind": "web", "criticality": "low"},
                    {"name": "extra", "kind": "web", "criticality": "low"},
                ]
            )
        )

        self.assertEqual(res.status_code, 200, res.text)

        with self.app.state.db.session() as s:
            self.assertEqual(s.get(Scope, "scope-prod").criticality, "high")
            self.assertEqual(
                sorted(row.name for row in s.query(Scope).all()), ["dev", "prod"]
            )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class CloudPermissionsTest(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        patcher = mock.patch(
            "app.services.configuration.service.ConfigurationService.set_cloud",
            side_effect=lambda id, target, source=None: {"target": target},
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def set_cloud(self, method: str = "put"):
        return getattr(self.client, method)(
            f"{APP}/cloud", json={"target": "aws/lambda"}, headers=self.h()
        )

    def test_setting_the_cloud_with_a_production_scope_needs_app_release(self):
        self.scopes("dev", "prod")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.set_cloud()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS), res.text
                )

        self.as_role("developer")
        res = self.set_cloud("post")
        self.assertEqual(res.status_code, 403, res.text)
        self.assertIn("prod", res.json()["detail"])

    def test_without_a_production_scope_app_configure_is_enough(self):
        self.scopes("dev")

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)

                self.assertEqual(
                    self.set_cloud().status_code, self.expected(role, CONFIGURERS)
                )


class GuardedChangesTest(unittest.TestCase):
    def test_a_deploy_table_that_does_not_parse_counts_as_changing_every_guarded_scope(
        self,
    ):
        from app.services.deploy_targets import guarded_changes

        before = {"deploy": {"targets": [target("live", "prod")]}}

        self.assertEqual(
            guarded_changes(["prod"], before, {"deploy": {"targets": [{}]}}),
            ["prod"],
        )
        self.assertEqual(guarded_changes(["prod"], before, {"deploy": "x"}), ["prod"])
        self.assertEqual(guarded_changes(["prod"], before, before), [])
        self.assertEqual(guarded_changes([], before, {}), [])


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RewritePermissionsCase(RoleCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.configs = ConfigStore(self.app.state.db)
        self.written: dict = self.config()

    def config(self, *targets: dict, runtime: str = "python3.12") -> dict:
        return {
            "project": {"name": "demo", "runtime": runtime},
            "deploy": {
                "targets": list(targets)
                or [target("live", "prod"), target("preview", "dev")]
            },
        }

    def reset(self) -> None:
        from app.repositories.workspace.source import get_registry

        self.configs.set(self.registry_id, self.config())
        get_registry().drafts.clear(self.registry_id)

    def write(self, root: Path) -> None:
        from action_platform.core.files import CONFIG_FILE
        from action_platform.core.manifest.manifest import dump_toml

        (root / CONFIG_FILE).write_text(dump_toml(self.written), encoding="utf-8")

    def stored_workflow(self) -> str:
        return self.configs.get(self.registry_id)["deploy"]["targets"][0]["workflow"]


class ServicePermissionsTest(RewritePermissionsCase):
    def setUp(self):
        super().setUp()
        from types import SimpleNamespace

        matrix = SimpleNamespace(services=[SimpleNamespace(name="cache", providers=[])])
        scaffolder = mock.Mock()
        scaffolder.apply_service.side_effect = lambda repo, service, root, provider: (
            self.write(root)
        )

        for patcher in (
            mock.patch(
                "app.services.configuration.service.TemplateRepos.resolve",
                return_value=(Path("."), matrix),
            ),
            mock.patch(
                "app.services.configuration.service.wired.scaffolder",
                return_value=scaffolder,
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def add(self):
        return self.client.post(
            f"{APP}/services", json={"name": "cache"}, headers=self.h()
        )

    def test_a_service_that_edits_a_target_of_a_production_scope_needs_app_release(
        self,
    ):
        self.written = self.config(
            {**target("live", "prod"), "workflow": "other.yml"},
            target("preview", "dev"),
        )

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.add()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 201), res.text
                )

        self.reset()
        self.as_role("developer")
        res = self.add()
        self.assertIn("prod", res.json()["detail"])
        self.assertIn("app.release", res.json()["detail"])
        self.assertEqual(self.stored_workflow(), "live.yml")

    def test_a_service_that_drops_a_production_target_needs_app_release(self):
        self.written = self.config(target("preview", "dev"))

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.add().status_code, self.expected(role, RELEASERS, 201)
                )

    def test_a_service_that_changes_the_runtime_keeps_the_stored_one(self):
        self.written = {**self.config(), "project": {"name": "demo", "runtime": "x"}}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.add().status_code, self.expected(role, CONFIGURERS, 201)
                )

    def test_a_service_off_production_stays_open_to_app_configure(self):
        self.written = self.config(
            target("live", "prod"), {**target("preview", "dev"), "workflow": "o.yml"}
        )

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.add().status_code, self.expected(role, CONFIGURERS, 201)
                )

        self.assertEqual(self.stored_workflow(), "live.yml")


class InstallPermissionsTest(RewritePermissionsCase):
    def setUp(self):
        super().setUp()
        from types import SimpleNamespace

        def install(root: Path, **_: object) -> SimpleNamespace:
            if self.written is not None:
                self.write(root)

            return SimpleNamespace(created=["platform.toml"], report=lambda: None)

        patcher = mock.patch(
            "app.services.configuration.service.install", side_effect=install
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def install(self):
        return self.client.post(
            f"{APP}/install", json={"type": "web", "ci": "github"}, headers=self.h()
        )

    def test_a_platform_toml_without_the_production_target_needs_app_release(self):
        self.written = {"project": {"name": "demo", "runtime": "python3.12"}}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)
                res = self.install()

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 201), res.text
                )

        self.reset()
        self.as_role("developer")
        res = self.install()
        self.assertIn("prod", res.json()["detail"])
        self.assertIn("app.release", res.json()["detail"])

    def test_a_runtime_change_with_a_production_target_needs_app_release(self):
        self.written = self.config(runtime="python3.13")

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.install().status_code, self.expected(role, RELEASERS, 201)
                )

    def test_an_install_that_leaves_production_as_it_is_needs_app_configure(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.install().status_code, self.expected(role, CONFIGURERS, 201)
                )

    def test_without_a_production_scope_app_configure_is_enough(self):
        from app.core.db.models import Scope

        with self.app.state.db.session() as s:
            s.get(Scope, "scope-prod").criticality = "low"

        self.written = {"project": {"name": "demo"}}

        for role in ROLES:
            with self.subTest(role=role):
                self.reset()
                self.as_role(role)

                self.assertEqual(
                    self.install().status_code, self.expected(role, CONFIGURERS, 201)
                )


class HeldServiceTest(ServicePermissionsTest):
    def hold(self) -> None:
        from app.modules.governance.services.approvals import PolicyService

        with self.app.state.db.session() as s:
            PolicyService(s).save(
                self.org["id"],
                None,
                {"email_approvers": False, "no_self_approval": True},
                [{"action": "app_settings", "enabled": True, "roles": ["maintainer"]}],
                None,
            )

    def test_a_service_that_rewrites_the_targets_waits_for_the_approval(self):
        self.hold()
        self.reset()
        self.as_role("owner")
        self.written = self.config(target("preview", "dev"))

        res = self.add()

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("Deploy targets", res.text)

    def test_a_service_that_leaves_the_targets_alone_is_added(self):
        import tomllib

        from action_platform.core.files import CONFIG_FILE
        from app.repositories.workspace.source import get_registry
        from app.services.workspace import Workspaces

        self.hold()
        self.reset()
        self.as_role("owner")

        with Workspaces(get_registry()).scratch(self.registry_id) as (_, root):
            before = (root / CONFIG_FILE).read_text(encoding="utf-8")

        self.written = {**tomllib.loads(before), "services": {"cache": {}}}

        res = self.add()

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(self.stored_workflow(), "live.yml")

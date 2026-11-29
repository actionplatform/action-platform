from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import tomllib

from action_platform.abc import Option, Plugin
from action_platform.core.scaffold.catalog import Cloud, Matrix
from action_platform.plugins import registry
from action_platform.plugins.state import PluginState
from app.services.deploy_targets import providers
from tests.support import seat_everywhere
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

BASE = "/api/v1/projects/p1/apps/a1/deploy-targets"


class Vault(Plugin):
    slug = "vault"
    name = "Vault"
    options = [Option("url", "URL", "url", required=True)]

    def register(self, surface):
        pass


@unittest.skipUnless(TestClient, "fastapi is not installed")
class DeployTargetsTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        registry.reset()
        providers.reset()
        self.addCleanup(registry.reset)
        self.addCleanup(providers.reset)
        loaded = registry.Loaded(Vault(), "apx-vault", "0.1.0")
        for patcher in (
            mock.patch.object(
                registry.Plugins, "find", staticmethod(lambda known=None: [loaded])
            ),
            mock.patch(
                "app.services.deploy_targets.providers.module.load_deploy_targets",
                return_value={"vault": object},
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        self.registry_id = self.register()
        self.scopes("dev", "prod")
        self.configs = ConfigStore(self.app.state.db)
        self.configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"target": "aws/lambda", "region": "us-east-1"},
            },
        )
        self.overlays = Path(self.tmp_path) / "overlays"
        (self.overlays / "cloud" / "aws" / "lambda").mkdir(parents=True)
        (self.overlays / "cloud" / "aws" / "lambda" / "LAMBDA.md").write_text(
            "x\n", encoding="utf-8"
        )
        (self.overlays / "cloud" / "vault").mkdir(parents=True)
        (self.overlays / "cloud" / "vault" / "VAULT.md").write_text(
            "x\n", encoding="utf-8"
        )
        matrix = Matrix(
            clouds=[
                Cloud("aws/lambda", "AWS Lambda", root=self.overlays),
                Cloud("vault", "Vault", root=self.overlays),
                Cloud("aws/amplify", "AWS Amplify", root=self.overlays),
            ]
        )
        self.matrix = matrix
        patcher = mock.patch(
            "app.services.deploy_targets.service.TemplateRepos.resolve",
            return_value=(self.overlays, matrix),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch(
            "app.services.configuration.service.TemplateRepos.resolve",
            return_value=(self.overlays, matrix),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def deploy(self) -> dict:
        return self.configs.get(self.registry_id)["deploy"]

    def post(self, **body):
        return self.client.post(BASE, json=body, headers=self.h())

    def test_a_legacy_app_lists_its_one_target(self):
        body = self.client.get(BASE, headers=self.h()).json()

        self.assertEqual(
            [
                (t["name"], t["kind"], t["run_by"], t["stages"], t["legacy"])
                for t in body["targets"]
            ],
            [("aws/lambda", "aws/lambda", "platform", [], True)],
        )
        self.assertEqual(body["targets"][0]["options"], {"region": "us-east-1"})
        self.assertEqual(body["scopes"], ["dev", "prod"])
        self.assertEqual(
            body["overlaps"], {"dev": ["aws/lambda"], "prod": ["aws/lambda"]}
        )
        self.assertIn("github_actions", body["runners"])

    def test_kinds_say_which_plugin_is_not_connected(self):
        kinds = {
            k["kind"]: k
            for k in self.client.get(BASE, headers=self.h()).json()["kinds"]
        }

        self.assertTrue(kinds["pypi"]["connected"])
        self.assertEqual(kinds["pypi"]["source"], "builtin")
        self.assertFalse(kinds["vault"]["connected"])
        self.assertIn("Settings", kinds["vault"]["reason"])
        self.assertEqual(kinds["vault"]["plugin"], "vault")
        self.assertEqual(kinds["vault"]["overlay"], "vault")

        from app.services.integrations.plugins import DbOptions

        DbOptions(
            self.app.state.db, "vault", self.org["id"], self.app.state.sealer
        ).set("url", "https://vault.example.com")
        kinds = {
            k["kind"]: k
            for k in self.client.get(BASE, headers=self.h()).json()["kinds"]
        }

        self.assertTrue(kinds["vault"]["connected"])
        self.assertIsNone(kinds["vault"]["reason"])

    def test_the_providers_load_once_until_the_registry_changes(self):
        with mock.patch(
            "app.services.deploy_targets.providers.module.load_deploy_targets",
            return_value={"vault": object},
        ) as load:
            for _ in range(3):
                self.client.get(BASE, headers=self.h())

            self.assertEqual(load.call_count, 1)

            with mock.patch.object(PluginState, "stamp", return_value=5.0):
                self.client.get(BASE, headers=self.h())
                self.client.get(BASE, headers=self.h())

            self.assertEqual(load.call_count, 2)

    def test_the_owners_of_many_plugins_cost_one_query(self):
        from sqlalchemy import event

        from app.services.integrations.plugins import DbOptions
        from app.services.integrations.plugins.connections import PLATFORM, owners_of

        DbOptions(
            self.app.state.db, "vault", self.org["id"], self.app.state.sealer
        ).set("url", "https://vault.example.com")
        statements: list[str] = []

        def record(conn, cursor, statement, *rest):
            statements.append(statement)

        event.listen(self.app.state.db.engine, "before_cursor_execute", record)
        self.addCleanup(
            event.remove, self.app.state.db.engine, "before_cursor_execute", record
        )

        with self.app.state.db.session() as db:
            owners = owners_of(db, ["vault", "b", "c", "d"], self.org["id"])

        plugin_queries = [s for s in statements if "plugin_option" in s]

        self.assertEqual(len(plugin_queries), 1)
        self.assertEqual(owners["vault"], self.org["id"])
        self.assertEqual({owners[k] for k in "bcd"}, {None})
        self.assertEqual(
            owners_of(self.app.state.db.sessions(), ["vault"], PLATFORM),
            {"vault": PLATFORM},
        )

    def test_an_overlay_no_plugin_deploys_is_listed_disabled_with_the_reason(self):
        kinds = {
            k["kind"]: k
            for k in self.client.get(BASE, headers=self.h()).json()["kinds"]
        }

        self.assertFalse(kinds["aws/amplify"]["connected"])
        self.assertEqual(kinds["aws/amplify"]["source"], "overlay")
        self.assertEqual(kinds["aws/amplify"]["overlay"], "aws/amplify")
        self.assertEqual(
            kinds["aws/amplify"]["reason"],
            "No plugin deploys aws/amplify on this platform.",
        )
        self.assertTrue(kinds["pypi"]["connected"])

    def exclude_vault_for_grpc(self):
        self.matrix.clouds[1].excludes = {"web/go/grpc": "needs HTTP/2"}
        self.configs.set(
            self.registry_id,
            {
                "project": {
                    "name": "demo",
                    "type": "web",
                    "stack": "go",
                    "template": "grpc",
                    "language": "go",
                },
                "deploy": {"target": "pypi"},
            },
        )

    def test_a_kind_the_template_excludes_is_not_offered_and_says_why(self):
        self.exclude_vault_for_grpc()
        body = self.client.get(BASE, headers=self.h()).json()
        kinds = {k["kind"]: k for k in body["kinds"]}

        self.assertFalse(kinds["vault"]["connected"])
        self.assertEqual(kinds["vault"]["reason"], "needs HTTP/2")
        self.assertIsNone(kinds["vault"]["overlay"])
        self.assertTrue(kinds["pypi"]["connected"])

    def test_an_overlay_only_cloud_the_template_excludes_says_why(self):
        self.matrix.clouds[2].excludes = {"web/node/express": "static sites only"}
        self.configs.set(
            self.registry_id,
            {
                "project": {
                    "type": "web",
                    "stack": "node",
                    "template": "express",
                    "language": "node",
                },
                "deploy": {"target": "pypi"},
            },
        )
        kinds = {
            k["kind"]: k
            for k in self.client.get(BASE, headers=self.h()).json()["kinds"]
        }

        self.assertFalse(kinds["aws/amplify"]["connected"])
        self.assertEqual(kinds["aws/amplify"]["reason"], "static sites only")
        self.assertIsNone(kinds["aws/amplify"]["overlay"])

    def test_adding_a_kind_the_template_excludes_is_refused_with_the_reason(self):
        self.exclude_vault_for_grpc()
        res = self.post(kind="vault", stages=["dev"])

        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()["detail"], "needs HTTP/2")

    def test_another_template_still_gets_the_kind(self):
        self.matrix.clouds[1].excludes = {"web/go/grpc": "needs HTTP/2"}
        kinds = {
            k["kind"]: k
            for k in self.client.get(BASE, headers=self.h()).json()["kinds"]
        }

        self.assertEqual(kinds["vault"]["overlay"], "vault")
        self.assertIn("Settings", kinds["vault"]["reason"])

    def test_the_second_target_converts_the_legacy_one_and_runs_in_ci(self):
        res = self.post(
            name="pypi",
            kind="pypi",
            run_by="github_actions",
            stages=["prod"],
            workflow="publish.yml",
            version_parameter="version",
        )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(
            self.deploy(),
            {
                "targets": [
                    {
                        "name": "aws/lambda",
                        "kind": "aws/lambda",
                        "overlay": True,
                        "region": "us-east-1",
                    },
                    {
                        "name": "pypi",
                        "kind": "pypi",
                        "run_by": "github_actions",
                        "stages": ["prod"],
                        "workflow": "publish.yml",
                        "version_parameter": "version",
                    },
                ]
            },
        )
        rows = {t["name"]: t for t in res.json()["targets"]}
        self.assertEqual(rows["pypi"]["workflow"], "publish.yml")
        self.assertFalse(rows["aws/lambda"]["legacy"])
        self.assertEqual(rows["pypi"]["overlay"], "not_needed")
        self.assertEqual(
            res.json()["overlaps"],
            {"dev": ["aws/lambda"], "prod": ["aws/lambda", "pypi"]},
        )

    def test_the_change_is_a_draft_until_exported(self):
        self.post(name="pypi", kind="pypi", run_by="github_actions", workflow="p.yml")

        manifest = self.client.get(
            "/api/v1/projects/p1/apps/a1/manifest", headers=self.h()
        ).json()
        self.assertFalse(manifest["mirrored"])
        self.assertEqual(
            len(tomllib.loads(manifest["content"])["deploy"]["targets"]), 2
        )

    def test_edit_rename_and_remove_return_to_the_short_form(self):
        self.post(name="pypi", kind="pypi", run_by="github_actions", workflow="p.yml")

        edited = self.client.put(
            f"{BASE}/pypi",
            json={
                "name": "publish",
                "kind": "pypi",
                "run_by": "github_actions",
                "workflow": "w.yml",
                "stages": ["dev"],
            },
            headers=self.h(),
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertEqual(
            [t["name"] for t in edited.json()["targets"]], ["aws/lambda", "publish"]
        )
        self.assertEqual(edited.json()["targets"][1]["stages"], ["dev"])

        gone = self.client.delete(f"{BASE}/publish", headers=self.h())
        self.assertEqual(gone.status_code, 204)
        self.assertEqual(self.deploy(), {"target": "aws/lambda", "region": "us-east-1"})

        missing = self.client.delete(f"{BASE}/publish", headers=self.h())
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(
            self.client.put(
                f"{BASE}/nope", json={"kind": "pypi"}, headers=self.h()
            ).status_code,
            404,
        )

    def test_a_target_name_with_a_slash_can_be_removed(self):
        self.post(name="pypi", kind="pypi", run_by="manual")

        self.assertEqual(
            self.client.delete(f"{BASE}/aws/lambda", headers=self.h()).status_code, 204
        )
        self.assertEqual(
            self.deploy(),
            {"targets": [{"name": "pypi", "kind": "pypi", "run_by": "manual"}]},
        )

    def test_refusals_name_the_reason(self):
        def refused(**body) -> str:
            res = self.post(**body)
            self.assertEqual(res.status_code, 400, res.text)
            return res.json()["detail"]

        self.assertIn(
            "exists", refused(name="aws/lambda", kind="aws/lambda", stages=["dev"])
        )
        self.assertIn(
            "does not have", refused(kind="pypi", run_by="manual", stages=["qa"])
        )
        self.assertIn("workflow", refused(kind="pypi", run_by="github_actions"))
        self.assertIn("needs a kind", refused(kind=" "))
        self.assertIn(
            "both run by the platform",
            refused(name="second", kind="aws/lambda", stages=["prod"]),
        )
        self.assertEqual(self.deploy(), {"target": "aws/lambda", "region": "us-east-1"})

    def test_disjoint_scopes_of_one_kind_are_accepted(self):
        self.client.put(
            f"{BASE}/aws/lambda",
            json={
                "name": "aws/lambda",
                "kind": "aws/lambda",
                "stages": ["dev"],
                "options": {"region": "us-east-1"},
            },
            headers=self.h(),
        )
        ok = self.post(
            name="lambda-prod",
            kind="aws/lambda",
            stages=["prod"],
            options={"region": "eu-west-1"},
        )

        self.assertEqual(ok.status_code, 201, ok.text)

    def test_an_overlay_is_applied_as_pending_changes(self):
        res = self.post(name="vault", kind="vault", overlay=True)

        self.assertEqual(res.status_code, 201, res.text)
        rows = {t["name"]: t for t in res.json()["targets"]}
        self.assertEqual(rows["vault"]["overlay"], "pending")
        self.assertEqual(rows["aws/lambda"]["overlay"], "pending")
        self.assertTrue(res.json()["pending"])
        self.assertTrue(self.deploy()["targets"][1]["overlay"])
        self.assertEqual(self.deploy()["targets"][0]["region"], "us-east-1")

    def test_a_target_without_its_overlay_can_apply_it_later(self):
        added = self.post(name="vault", kind="vault")
        rows = {t["name"]: t for t in added.json()["targets"]}
        self.assertEqual(rows["vault"]["overlay"], "missing")

        applied = self.client.put(f"{BASE}/vault/overlay", headers=self.h())

        self.assertEqual(applied.status_code, 200, applied.text)
        rows = {t["name"]: t for t in applied.json()["targets"]}
        self.assertEqual(rows["vault"]["overlay"], "pending")

    def test_an_overlay_the_kind_lacks_is_refused_and_nothing_is_saved(self):
        res = self.post(name="pypi", kind="pypi", run_by="manual", overlay=True)

        self.assertEqual(res.status_code, 400)
        self.assertIn("no overlay", res.json()["detail"])
        self.assertEqual(self.deploy(), {"target": "aws/lambda", "region": "us-east-1"})

    def docker_app(self, deploy: dict) -> None:
        (self.overlays / "cloud" / "docker").mkdir(parents=True)
        (self.overlays / "cloud" / "docker" / "Dockerfile").write_text(
            "FROM scratch\n", encoding="utf-8"
        )
        self.matrix.clouds.append(Cloud("docker", "Docker", root=self.overlays))
        self.configs.set(
            self.registry_id,
            {
                "project": {"name": "demo", "ci": "github"},
                "source_host": {"kind": "github", "repo": "Acme/Web-App"},
                "deploy": deploy,
            },
        )

    def test_a_docker_target_added_with_its_overlay_is_published_by_its_workflow(
        self,
    ):
        self.docker_app({"target": "aws/lambda", "region": "us-east-1"})

        res = self.post(name="docker", kind="docker", overlay=True)

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(
            self.deploy()["targets"][1],
            {
                "name": "docker",
                "kind": "docker",
                "image": "ghcr.io/acme/web-app",
                "run_by": "github_actions",
                "workflow": "deploy.yml",
                "overlay": True,
            },
        )

    def test_applying_the_docker_overlay_later_completes_a_bare_target(self):
        self.docker_app({"target": "docker"})

        applied = self.client.put(f"{BASE}/docker/overlay", headers=self.h())

        self.assertEqual(applied.status_code, 200, applied.text)
        self.assertEqual(
            self.deploy(),
            {
                "targets": [
                    {
                        "name": "docker",
                        "kind": "docker",
                        "overlay": True,
                        "image": "ghcr.io/acme/web-app",
                        "run_by": "github_actions",
                        "workflow": "deploy.yml",
                    }
                ]
            },
        )

    def test_what_the_form_sets_wins_over_what_the_overlay_would(self):
        self.docker_app({"target": "aws/lambda"})

        self.post(
            name="docker",
            kind="docker",
            overlay=True,
            options={"image": "registry.example.com/web"},
        )

        self.assertEqual(
            self.deploy()["targets"][1]["image"], "registry.example.com/web"
        )

    def test_viewers_read_but_cannot_change(self):
        with self.app.state.db.session() as s:
            seat_everywhere(s, "viewer")

        self.assertEqual(self.client.get(BASE, headers=self.h()).status_code, 200)
        self.assertEqual(self.post(kind="pypi", run_by="manual").status_code, 403)
        self.assertEqual(
            self.client.put(
                f"{BASE}/aws/lambda", json={"kind": "aws/lambda"}, headers=self.h()
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f"{BASE}/aws/lambda", headers=self.h()).status_code, 403
        )
        self.assertEqual(
            self.client.put(f"{BASE}/aws/lambda/overlay", headers=self.h()).status_code,
            403,
        )
        self.assertEqual(self.deploy(), {"target": "aws/lambda", "region": "us-east-1"})

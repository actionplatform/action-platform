"""While the project's policy holds app settings changes, no write reaches the deploy targets or branch protection without its request: a platform.toml that changes them, setting the cloud and applying a target's overlay are refused and point at the routes that ask for the approval; every other change goes through."""

from __future__ import annotations

from tests.roles import RELEASERS, ROLES
from tests.test_approval_gate import BASE
from tests.test_approval_settings import SettingsCase


class SettingsWritesCase(SettingsCase):
    def config(self, **changes) -> dict:
        return {
            "project": {"name": "demo"},
            "deploy": {"targets": [{"name": "mock", "kind": "mock"}]},
            **changes,
        }

    def write(self, data: dict, token=None):
        from action_platform.core.manifest.manifest import dump_toml

        return self.client.put(
            f"{BASE}/manifest", json={"content": dump_toml(data)}, headers=self.h(token)
        )

    def saved(self) -> dict:
        return self.configs.get(self.registry_id) or {}


class ManifestTest(SettingsWritesCase):
    def test_no_role_changes_the_deploy_targets_through_platform_toml(self):
        self.policy("app_settings")
        evil = self.config(deploy={"targets": [{"name": "evil", "kind": "mock"}]})

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.write(evil)

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertIn("Deploy targets", res.text)

        self.assertEqual(self.saved()["deploy"]["targets"][0]["name"], "mock")

    def test_branch_protection_through_platform_toml_is_refused_too(self):
        self.policy("app_settings")

        res = self.write(self.config(gitflow={"protection": {"enforce": False}}))

        self.assertEqual(res.status_code, 409, res.text)

    def test_protected_branches_through_platform_toml_are_refused_too(self):
        self.policy("app_settings")

        res = self.write(
            self.config(gitflow={"protection": {"enforce": True, "branches": ["x"]}})
        )

        self.assertEqual(res.status_code, 409, res.text)

    def test_the_stored_configuration_written_back_unchanged_goes_through(self):
        stored = self.config(
            deploy={
                "targets": [
                    {"name": "mock", "kind": "mock", "retries": 2, "env": {"A": "1"}}
                ]
            }
        )
        self.configs.set(self.registry_id, stored)
        self.policy("app_settings")

        res = self.write(stored)

        self.assertEqual(res.status_code, 200, res.text)

    def test_a_change_to_anything_else_goes_through(self):
        self.policy("app_settings")

        res = self.write(self.config(project={"name": "demo", "description": "x"}))

        self.assertEqual(res.status_code, 200, res.text)

    def test_without_the_policy_the_targets_change(self):
        res = self.write(
            self.config(deploy={"targets": [{"name": "other", "kind": "mock"}]})
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.saved()["deploy"]["targets"][0]["name"], "other")


class RewritingRoutesTest(SettingsWritesCase):
    def test_setting_the_cloud_is_refused_while_held(self):
        self.policy("app_settings")

        for method in ("put", "post"):
            res = getattr(self.client, method)(
                f"/api/v1/apps/{self.registry_id}/cloud",
                json={"target": "aws/lambda"},
                headers=self.h(),
            )

            self.assertEqual(res.status_code, 409, res.text)

    def test_applying_an_overlay_is_refused_while_held(self):
        self.policy("app_settings")

        res = self.client.put(f"{BASE}/deploy-targets/mock/overlay", headers=self.h())

        self.assertEqual(res.status_code, 409, res.text)
        self.assertIn("overlay on", res.text)

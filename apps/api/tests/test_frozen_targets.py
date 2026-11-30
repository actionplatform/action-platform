"""A deploy target serving a scope a freeze holds now stays as it is: it cannot be repointed, edited, added or removed by any role, through any route that writes the deploy targets or through an approved change, until the freeze lifts."""

from __future__ import annotations

import json

from tests.roles import RELEASERS, ROLES
from tests.test_approval_gate import BASE
from tests.test_frozen_scope import FrozenScopeCase
from tests.test_settings_writes import SettingsWritesCase


class FrozenTargetCase(FrozenScopeCase, SettingsWritesCase):
    def setUp(self):
        super().setUp()
        self.freeze(("critical",))

    def edit(self, method: str, name: str | None = "mock", token=None, **body):
        payload = {"name": name or "mock", "kind": "mock", **body}
        path = f"{BASE}/deploy-targets" + (f"/{name}" if method != "post" else "")

        if method == "delete":
            return self.client.delete(path, headers=self.h(token))

        return getattr(self.client, method)(path, json=payload, headers=self.h(token))

    def assertFrozen(self, res) -> None:
        self.assertEqual(res.status_code, 409, res.text)
        self.assertEqual(res.json()["detail"]["code"], "frozen", res.text)
        self.assertIn("scope.freeze", res.text)
        self.assertIn("edge", res.text)

    def stages(self) -> list:
        return [t.get("stages") for t in self.saved()["deploy"]["targets"]]


class TargetRoutesTest(FrozenTargetCase):
    def test_no_role_repoints_a_target_serving_a_frozen_scope(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.edit("put", stages=["dev"])

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertFrozen(res)

        self.assertEqual(self.stages(), [None])

    def test_no_role_removes_a_target_serving_a_frozen_scope(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.edit("delete")

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 409), res.text
                )

        self.assertEqual(len(self.saved()["deploy"]["targets"]), 1)

    def only(self, *stages: str) -> None:
        self.configs.set(
            self.registry_id,
            self.config(
                deploy={
                    "targets": [
                        {"name": "mock", "kind": "mock", "stages": list(stages)}
                    ]
                }
            ),
        )

    def test_a_new_target_serving_a_frozen_scope_is_refused(self):
        self.only("prod")

        self.assertFrozen(self.edit("post", "extra", stages=["edge"]))
        self.assertEqual(len(self.saved()["deploy"]["targets"]), 1)

    def test_a_target_pointed_at_a_frozen_scope_is_refused(self):
        self.configs.set(
            self.registry_id,
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            ),
        )

        self.assertFrozen(self.edit("put", stages=["dev", "edge"]))

    def test_a_target_serving_no_frozen_scope_changes(self):
        self.only("prod", "edge")

        res = self.edit("post", "devonly", stages=["dev"])
        self.assertEqual(res.status_code, 201, res.text)

        res = self.edit("put", "devonly", stages=["dev"], run_by="platform")
        self.assertEqual(res.status_code, 200, res.text)

        self.assertEqual(self.edit("delete", "devonly").status_code, 204)

    def test_applying_an_overlay_to_a_frozen_target_is_refused(self):
        self.assertFrozen(
            self.client.put(f"{BASE}/deploy-targets/mock/overlay", headers=self.h())
        )

    def test_once_the_freeze_lifts_the_target_changes(self):
        self.unfreeze()

        res = self.edit("put", stages=["dev"])

        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.stages(), [["dev"]])

    def test_a_token_limited_to_the_project_is_refused_the_same(self):
        token = self.token("read write release project:p1")

        self.assertFrozen(self.edit("put", token=token, stages=["dev"]))

    def test_another_organization_does_not_reach_the_target(self):
        bob = self.outsider()

        self.assertEqual(self.edit("put", token=bob, stages=["dev"]).status_code, 404)


class TargetWritesTest(FrozenTargetCase):
    def test_platform_toml_cannot_repoint_a_frozen_target(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.write(
                    self.config(
                        deploy={
                            "targets": [
                                {"name": "mock", "kind": "mock", "stages": ["dev"]}
                            ]
                        }
                    )
                )

                self.assertEqual(
                    res.status_code, self.expected(role, RELEASERS, 409), res.text
                )

                if res.status_code == 409:
                    self.assertFrozen(res)

        self.assertEqual(self.stages(), [None])

    def test_platform_toml_cannot_drop_a_frozen_target(self):
        self.assertFrozen(
            self.write(
                self.config(
                    deploy={
                        "targets": [
                            {"name": "other", "kind": "mock", "stages": ["dev"]}
                        ]
                    }
                )
            )
        )

    def test_platform_toml_that_leaves_frozen_targets_alone_is_saved(self):
        res = self.write(
            self.config(
                deploy={
                    "targets": [
                        {"name": "mock", "kind": "mock"},
                        {"name": "devonly", "kind": "mock", "stages": ["dev"]},
                    ]
                }
            )
        )

        self.assertEqual(res.status_code, 200, res.text)

    def test_setting_the_cloud_is_refused(self):
        for method in ("put", "post"):
            with self.subTest(method=method):
                self.assertFrozen(
                    getattr(self.client, method)(
                        f"/api/v1/apps/{self.registry_id}/cloud",
                        json={"target": "aws/lambda"},
                        headers=self.h(),
                    )
                )


class FrozenTargetChangeTest(FrozenTargetCase):
    def test_a_change_approved_once_the_freeze_holds_runs_nothing(self):
        self.unfreeze()
        self.policy("app_settings")
        id = self.held(self.edit("put", stages=["dev"]))
        self.freeze(("critical",))

        self.approve(id)

        self.assertEqual(self.stages(), [None])
        outcome = self.request(id, self.bea)["snapshot"].get("outcome") or {}
        self.assertIn("freeze", json.dumps(outcome))

    def test_a_frozen_target_opens_no_request(self):
        self.policy("app_settings")

        self.assertFrozen(self.edit("put", stages=["dev"]))
        self.assertFrozen(self.edit("delete"))

"""A platform.toml merged into the default branch during a freeze: the sync keeps the stored deploy targets and branch protection of a frozen scope, records the held change, and adopts it on the first sync after the freeze lifts; every other table is adopted at once."""

from __future__ import annotations

from datetime import datetime
from unittest import mock

from action_platform.core.manifest.manifest import dump_toml
from tests.roles import ROLES
from tests.test_approval_gate import BASE
from tests.test_frozen_targets import FrozenTargetCase

SYNCERS = ("owner", "admin", "maintainer", "deployer", "developer")


class FrozenSyncCase(FrozenTargetCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import RegistryEntry
        from app.repositories.workspace.snapshots import SnapshotStore

        with self.app.state.db.session() as s:
            s.get(
                RegistryEntry, self.registry_id
            ).url = "https://github.com/acme/demo.git"

        SnapshotStore(self.app.state.db).delete(self.registry_id)
        self.configs.set(self.registry_id, self.config())
        self.merged(self.config())

    def merged(self, data: dict, master: str = "m1") -> None:
        self.toml = dump_toml(data)
        self.master = master

    def sync(self, token=None):
        from action_platform.core.context import CommitRow
        from action_platform.core.flow.hosted.remote import RemoteRefs
        from action_platform.providers.source.github import SourceGithub
        from app.schemas import SourceCredentials
        from app.services.workspace.host import host_reader

        refs = RemoteRefs(
            branches={"main": self.master}, tags={}, default_branch="main"
        )
        files = {"platform.toml": self.toml, "LAST_VERSION": "1.0.0\n"}
        stamp = datetime(2026, 11, 27, 10)

        with (
            mock.patch(
                "app.services.projects.apps.inventory.remote_refs", return_value=refs
            ),
            mock.patch(
                "app.services.projects.apps.inventory.host_reader",
                side_effect=lambda credentials, repo: host_reader(
                    SourceCredentials(kind="github", token="ghp"), repo
                ),
            ),
            mock.patch.multiple(
                SourceGithub,
                file=mock.Mock(side_effect=lambda repo, ref, path: files.get(path)),
                tags=mock.Mock(return_value=[]),
                commits=mock.Mock(
                    return_value=[
                        CommitRow(sha="m1abcdef", subject="x", author="A", date=stamp)
                    ]
                ),
                compare=mock.Mock(return_value=[]),
            ),
        ):
            res = self.client.post(
                f"/api/v1/apps/{self.registry_id}/sync",
                headers=self.h(token),
            )

            if res.status_code == 202:
                self.work()

        return res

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

    def held(self) -> dict | None:
        return self.configs.held(self.registry_id)


class FrozenSyncTest(FrozenSyncCase):
    def test_no_role_repoints_a_frozen_target_through_a_merged_platform_toml(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )

        for role in ROLES:
            with self.subTest(role=role):
                self.as_role(role)
                res = self.sync()

                if role in SYNCERS:
                    self.assertEqual(res.status_code, 202, res.text)
                    self.assertEqual(self.held()["scopes"], ["edge"])
                else:
                    self.assertIn(res.status_code, (403, 404), res.text)

                self.assertEqual(self.stages(), [None])

    def test_a_new_target_serving_a_frozen_scope_waits(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [
                        {"name": "mock", "kind": "mock"},
                        {"name": "extra", "kind": "mock", "stages": ["edge"]},
                    ]
                }
            )
        )

        self.assertEqual(self.sync().status_code, 202)
        self.assertEqual(
            [t["name"] for t in self.saved()["deploy"]["targets"]], ["mock"]
        )
        self.assertEqual(
            [t["name"] for t in self.held()["deploy"]["targets"]], ["mock", "extra"]
        )

    def test_branch_protection_waits_while_a_scope_is_frozen(self):
        self.configs.set(
            self.registry_id,
            self.config(gitflow={"protection": {"enforce": True}}),
        )
        self.merged(self.config(gitflow={"protection": {"enforce": False}}))

        self.sync()

        self.assertEqual(self.saved()["gitflow"]["protection"], {"enforce": True})
        self.assertEqual(self.held()["protection"], {"enforce": False})

    def test_the_rest_of_the_file_is_adopted_at_once(self):
        self.merged(
            self.config(
                project={"name": "demo", "runtime": "python3.13"},
                release={"changelog": False},
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                },
            )
        )

        self.sync()

        self.assertEqual(self.saved()["project"]["runtime"], "python3.13")
        self.assertEqual(self.saved()["release"], {"changelog": False})
        self.assertEqual(self.stages(), [None])

    def test_a_target_serving_only_unfrozen_scopes_is_adopted(self):
        self.only("prod", "edge")
        self.merged(
            self.config(
                deploy={
                    "targets": [
                        {"name": "mock", "kind": "mock", "stages": ["prod", "edge"]},
                        {"name": "devonly", "kind": "mock", "stages": ["dev"]},
                    ]
                }
            )
        )

        self.sync()

        self.assertEqual(
            [t["name"] for t in self.saved()["deploy"]["targets"]],
            ["mock", "devonly"],
        )
        self.assertIsNone(self.held())

    def test_the_held_change_is_adopted_on_the_first_sync_after_the_freeze(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )
        self.sync()
        self.unfreeze()

        self.assertEqual(self.sync().status_code, 202)
        self.assertEqual(self.stages(), [["dev"]])
        self.assertIsNone(self.held())

    def test_a_change_reverted_before_the_freeze_lifts_is_no_longer_held(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )
        self.sync()
        self.merged(self.config(), master="m2")
        self.sync()

        self.assertIsNone(self.held())
        self.assertEqual(self.stages(), [None])

    def test_a_token_limited_to_the_project_is_held_the_same(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )
        res = self.sync(self.token("read write release project:p1"))

        self.assertEqual(res.status_code, 202, res.text)
        self.assertEqual(self.stages(), [None])
        self.assertEqual(self.held()["scopes"], ["edge"])

    def test_another_organization_does_not_sync_the_app(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )
        res = self.sync(self.outsider())

        self.assertIn(res.status_code, (403, 404), res.text)
        self.assertEqual(self.stages(), [None])
        self.assertIsNone(self.held())

    def test_without_a_freeze_the_merged_targets_are_adopted(self):
        self.unfreeze()
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )

        self.sync()

        self.assertEqual(self.stages(), [["dev"]])
        self.assertIsNone(self.held())

    def test_the_deploy_targets_page_shows_what_waits(self):
        self.merged(
            self.config(
                deploy={
                    "targets": [{"name": "mock", "kind": "mock", "stages": ["dev"]}]
                }
            )
        )
        self.sync()

        body = self.client.get(f"{BASE}/deploy-targets", headers=self.h()).json()

        self.assertEqual(body["held"]["scopes"], ["edge"])
        self.assertEqual(body["held"]["deploy"]["targets"][0]["stages"], ["dev"])

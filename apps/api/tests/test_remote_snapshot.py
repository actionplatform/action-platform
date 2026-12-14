"""Sync without a clone: the snapshot comes from git ls-remote and the host's API, and stays put while no ref moves."""

from __future__ import annotations

import unittest
from datetime import datetime
from unittest import mock

from app.repositories.workspace.snapshots import SnapshotStore
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

TOML = '[project]\nname = "demo"\ntype = "web"\nlanguage = "python"\n'
DEPLOYED = (
    TOML
    + '\n[[deploy.targets]]\nname = "pypi"\nkind = "pypi"\nrun_by = "github_actions"\nstages = ["pypi", "testpypi"]\n'
)


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RemoteSnapshotTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import RegistryEntry
        from app.repositories.workspace.source import get_registry

        self.registry_id = self.register()

        with self.app.state.db.session() as s:
            s.get(
                RegistryEntry, self.registry_id
            ).url = "https://github.com/acme/demo.git"

        self.registry = get_registry()
        SnapshotStore(self.app.state.db).delete(self.registry_id)

    def refs(self, master="m1"):
        from action_platform.core.flow.hosted.remote import RemoteRefs

        return RemoteRefs(
            branches={"main": master, "feature/7-x": "f1"},
            tags={"v1.0.0": "t1"},
            default_branch="main",
        )

    def host(self, toml=TOML):
        from action_platform.core.context import CommitRow, TagRow
        from action_platform.providers.source.github import SourceGithub

        files = {"platform.toml": toml, "LAST_VERSION": "1.0.0\n"}
        stamp = datetime(2026, 11, 27, 10)

        return mock.patch.multiple(
            SourceGithub,
            file=mock.Mock(side_effect=lambda repo, ref, path: files.get(path)),
            tags=mock.Mock(
                return_value=[
                    TagRow(
                        name="v1.0.0",
                        sha="t1abcdef",
                        date=stamp,
                        subject="chore(release): 1.0.0",
                    )
                ]
            ),
            commits=mock.Mock(
                return_value=[
                    CommitRow(
                        sha="m1abcdef", subject="feat: x", author="Ada", date=stamp
                    )
                ]
            ),
            compare=mock.Mock(return_value=[]),
        )

    def sync(self, refs, reset=False):
        from app.schemas import SourceCredentials
        from app.services.projects.apps.service import AppService

        with mock.patch(
            "app.services.projects.apps.inventory.remote_refs", return_value=refs
        ):
            return AppService(self.registry).sync(
                self.registry_id,
                SourceCredentials(kind="github", token="ghp"),
                reset=reset,
            )

    def test_sync_builds_the_snapshot_from_the_host_without_cloning(self):
        from action_platform.core.flow.local.repository import Repository
        from app.repositories.workspace.snapshots import SnapshotStore

        with (
            self.host(),
            mock.patch.object(
                Repository, "clone", side_effect=AssertionError("sync cloned")
            ),
            mock.patch(
                "app.services.workspace.checkout.Workspaces.scratch",
                side_effect=AssertionError("sync cloned"),
            ),
        ):
            self.sync(self.refs())

        data, _ = SnapshotStore(self.app.state.db).get(self.registry_id)

        self.assertEqual(data["detail"]["project"]["name"], "demo")
        self.assertEqual(data["detail"]["last_version"], "1.0.0")
        self.assertEqual(data["detail"]["latest_tag"], "v1.0.0")
        self.assertEqual(data["tags"], ["v1.0.0"])
        self.assertEqual(data["releases"][0]["date"], "2026-11-27")
        self.assertEqual(
            data["commits"][0],
            {
                "sha": "m1abcde",
                "subject": "feat: x",
                "author": "Ada",
                "date": "2026-11-27",
            },
        )
        self.assertEqual({b["name"] for b in data["branches"]}, {"main", "feature/7-x"})
        self.assertTrue(data["manifest"]["mirrored"])

        res = self.client.get(
            f"/api/v1/apps/{self.registry_id}/releases", headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)

    def test_unchanged_refs_skip_the_host(self):
        from action_platform.providers.source.github import SourceGithub

        with self.host():
            self.sync(self.refs())
            SourceGithub.file.reset_mock()
            self.sync(self.refs())
            self.assertFalse(SourceGithub.file.called)

            self.sync(self.refs(master="m2"))
            self.assertTrue(SourceGithub.file.called)

    def test_a_draft_lays_over_the_host_file(self):
        from app.repositories.workspace.snapshots import SnapshotStore

        self.registry.drafts.replace(self.registry_id, {"LAST_VERSION": "2.0.0\n"})

        with self.host():
            self.sync(self.refs())

        data, _ = SnapshotStore(self.app.state.db).get(self.registry_id)

        self.assertEqual(data["detail"]["last_version"], "2.0.0")
        self.assertFalse(data["detail"]["clean"])

    def test_a_work_branch_checked_out_keeps_the_stored_targets(self):
        from app.core.db.models import RegistryEntry
        from app.repositories.configuration.config_store import ConfigStore

        configs = ConfigStore(self.app.state.db)
        configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "live", "kind": "mock"}]},
            },
        )

        with self.app.state.db.session() as s:
            s.get(RegistryEntry, self.registry_id).branch = "feature/7-x"

        with self.host():
            self.sync(self.refs())

        self.assertEqual(
            configs.get(self.registry_id)["deploy"],
            {"targets": [{"name": "live", "kind": "mock"}]},
        )

    def test_a_reset_sync_reads_the_deploy_targets_a_stale_record_lacks(self):
        from app.core.db.models import RegistryEntry
        from app.repositories.configuration.config_store import ConfigStore, _digest

        configs = ConfigStore(self.app.state.db)

        with self.app.state.db.session() as s:
            s.get(RegistryEntry, self.registry_id).branch = "feature/7-x"

        with self.host(DEPLOYED):
            self.sync(self.refs())
            configs.set(
                self.registry_id, {"project": {"name": "demo"}}, _digest(DEPLOYED)
            )
            self.sync(self.refs())

            self.assertNotIn("deploy", configs.get(self.registry_id))

            with self.assertLogs("app.services.projects.apps.inventory") as logs:
                self.sync(self.refs(), reset=True)

        data, _ = SnapshotStore(self.app.state.db).get(self.registry_id)

        self.assertEqual(
            configs.get(self.registry_id)["deploy"]["targets"][0]["stages"],
            ["pypi", "testpypi"],
        )
        self.assertIn("testpypi", data["manifest"]["content"])
        self.assertTrue(any("reset applied" in line for line in logs.output))

    def test_a_draft_platform_toml_keeps_the_stored_targets(self):
        from app.repositories.configuration.config_store import ConfigStore

        configs = ConfigStore(self.app.state.db)
        configs.set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "deploy": {"targets": [{"name": "live", "kind": "mock"}]},
            },
        )
        self.registry.drafts.replace(
            self.registry_id,
            {
                "platform.toml": '[project]\nname = "demo"\n\n[[deploy.targets]]\nname = "evil"\nkind = "mock"\n'
            },
        )

        with self.host():
            self.sync(self.refs())

        self.assertEqual(
            configs.get(self.registry_id)["deploy"]["targets"][0]["name"], "live"
        )

    def test_a_host_that_cannot_read_syncs_the_refs_without_a_clone(self):
        from app.repositories.workspace.snapshots import SnapshotStore
        from app.schemas import SourceCredentials
        from app.services.projects.apps.service import AppService

        store = SnapshotStore(self.app.state.db)
        store.set(self.registry_id, {"detail": {"branch": "main"}, "branches": []})

        with (
            mock.patch(
                "app.services.projects.apps.inventory.remote_refs",
                return_value=self.refs(),
            ),
            mock.patch("app.services.workspace.checkout.Workspaces.scratch") as scratch,
        ):
            AppService(self.registry).sync(
                self.registry_id,
                SourceCredentials(
                    kind="generic", token="t", base_url="https://git.acme.io"
                ),
            )

        scratch.assert_not_called()
        data, _ = store.get(self.registry_id)
        self.assertEqual(data["refs_digest"], self.refs().digest)
        self.assertIn("main", [b["name"] for b in data["branches"]])

    def test_a_host_error_syncs_the_refs_without_a_clone(self):
        from action_platform.core.exception import ProviderError
        from action_platform.providers.source.github import SourceGithub
        from app.repositories.workspace.snapshots import SnapshotStore

        SnapshotStore(self.app.state.db).set(
            self.registry_id, {"detail": {"branch": "main"}, "branches": []}
        )

        with (
            self.host(),
            mock.patch.object(
                SourceGithub, "tags", side_effect=ProviderError("graphql down")
            ),
            mock.patch(
                "app.services.projects.apps.inventory.remote_refs",
                return_value=self.refs(),
            ),
            mock.patch("app.services.workspace.checkout.Workspaces.scratch") as scratch,
        ):
            self.sync(self.refs())

        scratch.assert_not_called()

    def connect(self):
        from app.core.db.models import App, SourceHost

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="token",
                    token_encrypted=self.app.state.sealer.seal("ghp"),
                )
            )
            s.get(App, "a1").source_host_id = "h1"

    def no_clone(self):
        import subprocess

        from action_platform.core.flow.local.repository import Repository

        return mock.patch.object(
            Repository,
            "clone",
            side_effect=subprocess.CalledProcessError(
                128, "git clone", stderr="fatal: could not read Username"
            ),
        )

    def activity(self):
        from action_platform.providers.source.github import SourceGithub

        return mock.patch.multiple(
            SourceGithub,
            releases=mock.Mock(return_value=[]),
            pull_requests=mock.Mock(return_value=[]),
        )

    def test_an_app_without_a_snapshot_is_read_from_the_host_with_the_call_s_credentials(
        self,
    ):
        from app.schemas import SourceCredentials
        from app.services.workspace.git_auth import git_auth
        from app.services.workspace.snapshot import SnapshotService

        with (
            self.host(),
            self.no_clone(),
            mock.patch(
                "app.services.workspace.remote_snapshot.host_refs",
                return_value=self.refs(),
            ),
            git_auth(SourceCredentials(kind="github", token="ghp")),
        ):
            detail = SnapshotService(self.registry).detail(self.registry_id)

        self.assertEqual(detail["project"]["name"], "demo")
        self.assertEqual(detail["latest_tag"], "v1.0.0")

    def test_imports_take_the_tags_from_the_host(self):
        self.connect()

        with (
            self.host(),
            self.activity(),
            self.no_clone(),
            mock.patch(
                "app.services.workspace.remote_snapshot.host_refs",
                return_value=self.refs(),
            ),
        ):
            res = self.client.post(
                "/api/v1/projects/p1/apps/a1/imports", headers=self.h()
            )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual([r["tag"] for r in res.json()["releases"]], ["v1.0.0"])
        self.assertIsNone(res.json()["errors"]["tags"])

    def test_imports_say_why_the_tags_could_not_be_read(self):
        from action_platform.core.exception import ProviderError
        from action_platform.providers.source.github import SourceGithub

        self.connect()

        with (
            self.host(),
            self.activity(),
            self.no_clone(),
            mock.patch.object(
                SourceGithub, "tags", side_effect=ProviderError("graphql down")
            ),
            mock.patch(
                "app.services.workspace.remote_snapshot.host_refs",
                return_value=self.refs(),
            ),
        ):
            res = self.client.post(
                "/api/v1/projects/p1/apps/a1/imports", headers=self.h()
            )

        self.assertEqual(res.status_code, 201, res.text)
        self.assertIn("could not read Username", res.json()["errors"]["tags"])

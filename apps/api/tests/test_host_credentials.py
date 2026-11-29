from __future__ import annotations

import unittest
from datetime import timedelta
from unittest import mock

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ReconnectedHostCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import (
            App,
            OrganizationSetting,
            RegistryEntry,
            SourceHost,
        )

        self.registry_id = self.register()
        self.sealer = self.app.state.sealer

        with self.app.state.db.session() as s:
            s.add(
                OrganizationSetting(
                    organization_id=self.org["id"],
                    git_author_name="Bot",
                    git_author_email="bot@acme.io",
                )
            )
            s.add(
                SourceHost(
                    id="h2",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="oauth",
                    token_encrypted=self.sealer.seal("gho_new"),
                )
            )
            s.get(RegistryEntry, self.registry_id).url = "https://github.com/acme/app"
            s.get(App, "a1").source_host_id = "removed"

    def linked(self) -> str | None:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            return s.get(App, "a1").source_host_id

    def test_reading_the_app_host_never_writes(self):
        from app.core.db.models import App
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with self.app.state.db.session() as s:
            directory = IntegrationsDirectory(s, self.sealer)
            app = s.get(App, "a1")
            host_id = directory.app_host_id(self.org["id"], app)
            token = directory.for_app(self.org["id"], app).token

        self.assertEqual((host_id, token, self.linked()), ("h2", "gho_new", "removed"))

    def test_relink_stores_the_reconnected_host(self):
        from app.core.db.models import App
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with self.app.state.db.session() as s:
            IntegrationsDirectory(s, self.sealer).relink_app_host(
                self.org["id"], s.get(App, "a1")
            )

        self.assertEqual(self.linked(), "h2")

    def test_session_and_registry_resolvers_agree_and_carry_the_author(self):
        from app.core.db.models import App
        from app.services.integrations.hosts import AppHostCredentials

        resolver = AppHostCredentials(self.app.state.db, self.sealer)

        with self.app.state.db.session() as s:
            of_app = resolver.of(self.org["id"], s.get(App, "a1"))

        of_registry = resolver.of_registry(self.registry_id)

        self.assertEqual(of_app, of_registry)
        self.assertEqual(
            (of_registry.token, of_registry.author_name, of_registry.author_email),
            ("gho_new", "Bot", "bot@acme.io"),
        )

    def test_without_author_only_the_token_is_handed_out(self):
        from app.core.db.models import App
        from app.services.integrations.hosts import HostCredentials
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with self.app.state.db.session() as s:
            found = HostCredentials(IntegrationsDirectory(s, self.sealer)).for_app(
                self.org["id"], s.get(App, "a1")
            )

        self.assertEqual((found.token, found.author_name), ("gho_new", None))

    def apps(self):
        from app.repositories.configuration.config_store import ConfigStore
        from app.repositories.workspace.source import get_registry
        from app.services.projects.apps import AppService

        return AppService(get_registry(), ConfigStore(self.app.state.db))

    def test_ci_runner_of_a_private_repository_gets_the_token(self):
        from app.core.db.models import App
        from app.services.ci import CiService

        built = []

        def build(kind, **kwargs):
            built.append((kind, kwargs["token"]))

        with (
            mock.patch("app.services.ci.service.build_ci_runner", build),
            self.app.state.db.session() as s,
        ):
            ci = CiService(s, self.sealer)
            app = s.get(App, "a1")
            ci.runner_for(self.org["id"], app, "acme/app")
            kind = ci.kind_of(self.org["id"], app)

        self.assertEqual(kind, "github_actions")
        self.assertEqual(built, [("github_actions", "gho_new")])

    def test_deleting_the_repository_of_a_private_app_uses_the_token(self):
        from app.core.db.models import App
        from app.services.integrations.hosts.directory import IntegrationsDirectory
        from app.services.projects.apps.remote import AppRemote

        seen = []

        def delete(_self, registry_id, credentials):
            seen.append(credentials.token)

            return "acme/app"

        with (
            mock.patch.object(
                AppRemote, "repository_of", return_value=("github", "acme/app")
            ),
            mock.patch.object(AppRemote, "delete_repository", delete),
            self.app.state.db.session() as s,
        ):
            self.apps().delete_through_host(
                IntegrationsDirectory(s, self.sealer), self.org["id"], s.get(App, "a1")
            )

        self.assertEqual(seen, ["gho_new"])

    def test_sync_relinks_and_reads_the_manifest_with_the_token(self):
        from app.core.db.models import App, Organization
        from app.services.activity import ActivityService
        from app.services.projects.organization_import.directory import (
            ImportDirectory,
        )
        from app.services.projects.service import ProjectService
        from app.services.workspace.snapshot import SnapshotService

        seen = []

        def reader(credentials, repo):
            seen.append(credentials.token if credentials else None)

            return mock.Mock(file=mock.Mock(return_value="[project]"))

        def sync_all(_self, app_id, creds, repo, tags=None):
            seen.append(creds.token if creds else None)

            return {}

        with (
            mock.patch("app.services.projects.service.host_reader", reader),
            mock.patch.object(ActivityService, "sync_all", sync_all),
            mock.patch.object(SnapshotService, "releases", return_value=[]),
            self.app.state.db.session() as s,
        ):
            service = ProjectService(ImportDirectory(s, self.sealer), self.apps())
            org = s.get(Organization, self.org["id"])
            app = s.get(App, "a1")
            service.sync_activity(org, app)
            manifest = service._has_manifest(org, app)

        self.assertEqual((seen, manifest), (["gho_new", "gho_new"], True))
        self.assertEqual(self.linked(), "h2")

    def test_a_scratch_clone_runs_with_the_reconnected_token(self):
        from action_platform.core.flow.local import git as core_git
        from action_platform.core.flow.local.repository import Repository
        from app.repositories.workspace.source import get_registry
        from app.services.integrations.hosts import AppHostCredentials
        from app.services.workspace import git_auth
        from app.services.workspace.checkout import Workspaces

        seen = []

        def clone(url, path, **kwargs):
            seen.append(dict(core_git.AUTH_ENV.get() or {}))

            raise RuntimeError("no network in tests")

        git_auth.use_resolver(AppHostCredentials(self.app.state.db, self.sealer))
        self.addCleanup(git_auth.use_resolver, None)

        with (
            mock.patch.object(Repository, "clone", side_effect=clone),
            self.assertRaises(RuntimeError),
            Workspaces(get_registry()).scratch(self.registry_id),
        ):
            pass

        self.assertEqual(seen[0].get("AP_GIT_TOKEN"), "gho_new")
        self.assertEqual(seen[0].get("GIT_AUTHOR_NAME"), "Bot")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ConcurrentRefreshCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import SourceHost
        from app.core.shared.clock import now
        from app.services.integrations.hosts import GitlabProvider

        self.client.put(
            "/api/v1/oauth/apps/gitlab",
            json={"client_id": "cid", "client_secret": "sec"},
            headers=self.h(),
        )
        self.sealer = self.app.state.sealer
        self.refreshed = []
        refreshed = self.refreshed

        class FakeGitlab(GitlabProvider):
            def refresh(self, app, refresh_token):
                refreshed.append(refresh_token)

                return f"fresh-{len(refreshed)}", "r2", now() + timedelta(hours=1)

        self.provider = FakeGitlab()

        with self.app.state.db.session() as s:
            s.add(
                SourceHost(
                    id="h1",
                    organization_id=self.org["id"],
                    kind="gitlab",
                    name="GitLab · ana",
                    token_encrypted=self.sealer.seal("old"),
                    refresh_token_encrypted=self.sealer.seal("r1"),
                    expires_at=now() - timedelta(hours=1),
                    auth_kind="oauth",
                    login="ana",
                )
            )

    def directory(self, session):
        from app.services.integrations.hosts import HostProviders
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        return IntegrationsDirectory(
            session, self.sealer, providers=HostProviders(self.provider)
        )

    def test_an_expiring_token_is_refreshed_under_the_row_lock(self):
        from app.repositories.integrations import HostsReads

        locked = []
        original = HostsReads.locked_host

        def spy(_self, host_id):
            locked.append(host_id)

            return original(_self, host_id)

        with (
            mock.patch.object(HostsReads, "locked_host", spy),
            self.app.state.db.session() as s,
        ):
            token = self.directory(s).credentials_for(self.org["id"], "h1").token

        self.assertEqual((token, locked, self.refreshed), ("fresh-1", ["h1"], ["r1"]))

    def test_a_refresh_another_session_committed_is_not_spent_again(self):
        with self.app.state.db.session() as first:
            stale = self.directory(first)
            stale.host(self.org["id"], "h1")

            with self.app.state.db.session() as second:
                self.directory(second).credentials_for(self.org["id"], "h1")

            token = stale.credentials_for(self.org["id"], "h1").token

        self.assertEqual((token, self.refreshed), ("fresh-1", ["r1"]))

    def test_the_lock_is_a_select_for_update(self):
        from sqlalchemy.dialects import postgresql

        statements = []

        def capture(_self, statement, *args, **kwargs):
            statements.append(statement)

            raise RuntimeError("stop")

        with self.app.state.db.session() as s:
            directory = self.directory(s)

            with (
                mock.patch.object(type(s), "execute", capture),
                self.assertRaises(RuntimeError),
            ):
                directory.locked_host("h1")

        self.assertIn(
            "FOR UPDATE", str(statements[0].compile(dialect=postgresql.dialect()))
        )


if __name__ == "__main__":
    unittest.main()

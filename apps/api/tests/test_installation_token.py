from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.exception import ProviderError
from app.services.integrations.hosts import installation_token
from app.services.integrations.hosts.github_app import GithubApp, Installation
from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

GRANTED = {"contents": "write", "pull_requests": "write", "metadata": "read"}


def installed(permissions=None):
    return Installation(
        "77", "acme", True, dict(GRANTED if permissions is None else permissions)
    )


@unittest.skipUnless(TestClient, "fastapi is not installed")
class InstallationTokenCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import (
            App,
            OAuthApp,
            OrganizationSetting,
            RegistryEntry,
            SourceHost,
        )

        installation_token.forget()
        self.addCleanup(installation_token.forget)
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
                    id="h1",
                    organization_id=self.org["id"],
                    kind="github",
                    name="GitHub",
                    auth_kind="oauth",
                    token_encrypted=self.sealer.seal("gho_user"),
                    username="someone",
                )
            )
            s.add(
                OAuthApp(
                    organization_id=self.org["id"],
                    provider="github",
                    client_id="Iv1.abc",
                    client_secret_encrypted=self.sealer.seal("secret"),
                    slug="ap-acme",
                    app_id="4242",
                    private_key_encrypted=self.sealer.seal("pem"),
                )
            )
            s.get(RegistryEntry, self.registry_id).url = "https://github.com/acme/app"
            s.get(App, "a1").source_host_id = "h1"

    def resolve(self, installation=None, as_app=True, token="ghs_app"):
        from app.core.db.models import App
        from app.services.integrations.hosts import HostCredentials
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with (
            mock.patch.object(
                GithubApp, "installation", return_value=installation
            ) as looked,
            mock.patch.object(GithubApp, "token", return_value=token) as minted,
            self.app.state.db.session() as s,
        ):
            found = HostCredentials(IntegrationsDirectory(s, self.sealer)).for_app(
                self.org["id"], s.get(App, "a1"), with_author=True, as_app=as_app
            )

        return found, looked, minted

    def test_writes_use_the_installation_token_of_the_github_app(self):
        found, looked, minted = self.resolve(installed())

        self.assertEqual(
            (found.kind, found.token, found.username),
            ("github", "ghs_app", None),
        )
        self.assertEqual(
            (found.author_name, found.author_email), ("Bot", "bot@acme.io")
        )
        looked.assert_called_once_with("acme/app")
        self.assertEqual(minted.call_args.args[0], "acme/app")

    def test_reads_keep_the_connection_token(self):
        found, looked, minted = self.resolve(installed(), as_app=False)

        self.assertEqual((found.token, found.username), ("gho_user", "someone"))
        looked.assert_not_called()
        minted.assert_not_called()

    def test_an_app_not_installed_on_the_repository_leaves_the_connection_token(self):
        found, _, minted = self.resolve(None)

        self.assertEqual(found.token, "gho_user")
        minted.assert_not_called()

    def test_an_installation_without_pull_requests_write_leaves_the_connection_token(
        self,
    ):
        found, _, minted = self.resolve(
            installed({"contents": "write", "pull_requests": "read"})
        )

        self.assertEqual(found.token, "gho_user")
        minted.assert_not_called()

    def test_github_refusing_the_token_leaves_the_connection_token(self):
        from app.core.db.models import App
        from app.services.integrations.hosts import HostCredentials
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        with (
            mock.patch.object(GithubApp, "installation", return_value=installed()),
            mock.patch.object(GithubApp, "token", side_effect=ProviderError("502")),
            self.app.state.db.session() as s,
        ):
            found = HostCredentials(IntegrationsDirectory(s, self.sealer)).for_app(
                self.org["id"], s.get(App, "a1"), as_app=True
            )

        self.assertEqual(found.token, "gho_user")

    def test_a_token_minted_minutes_ago_is_handed_out_again(self):
        self.resolve(installed(), token="ghs_first")
        found, looked, minted = self.resolve(installed(), token="ghs_second")

        self.assertEqual(found.token, "ghs_first")
        looked.assert_not_called()
        minted.assert_not_called()

    def test_an_old_token_is_not_handed_out_again(self):
        with mock.patch.object(installation_token.time, "monotonic", return_value=0.0):
            self.resolve(installed(), token="ghs_first")

        with mock.patch.object(
            installation_token.time,
            "monotonic",
            return_value=installation_token.FRESH + 1,
        ):
            found, _, _ = self.resolve(installed(), token="ghs_second")

        self.assertEqual(found.token, "ghs_second")

    def test_a_gitlab_connection_keeps_its_token(self):
        from app.core.db.models import RegistryEntry, SourceHost

        with self.app.state.db.session() as s:
            host = s.get(SourceHost, "h1")
            host.kind = "gitlab"
            host.name = "GitLab"
            s.get(RegistryEntry, self.registry_id).url = "https://gitlab.com/acme/app"

        found, looked, _ = self.resolve(installed())

        self.assertEqual((found.kind, found.token), ("gitlab", "gho_user"))
        looked.assert_not_called()

    def test_a_github_enterprise_connection_keeps_its_token(self):
        from app.core.db.models import RegistryEntry, SourceHost

        with self.app.state.db.session() as s:
            s.get(SourceHost, "h1").base_url = "https://git.acme.io/api/v3"
            s.get(RegistryEntry, self.registry_id).url = "https://git.acme.io/acme/app"

        found, looked, _ = self.resolve(installed())

        self.assertEqual(found.token, "gho_user")
        looked.assert_not_called()

    def test_without_the_app_private_key_the_connection_token_is_kept(self):
        from app.core.db.models import OAuthApp

        with self.app.state.db.session() as s:
            s.get(OAuthApp, (self.org["id"], "github")).private_key_encrypted = None

        found, looked, _ = self.resolve(installed())

        self.assertEqual(found.token, "gho_user")
        looked.assert_not_called()

    def test_only_the_rules_that_write_on_the_host_ask_for_the_app(self):
        from app.core.access.rules import rule_for

        writes = {
            "release",
            "merge",
            "branches",
            "checkout",
            "pull-request",
            "push",
            "commit",
        }

        for action in sorted(writes | {"sync", "issues"}):
            rule = rule_for("POST", f"apps/x/{action}")
            self.assertEqual(rule.as_app, action in writes, action)

    def test_a_release_job_carries_the_installation_token(self):
        from app.services.jobs.context import JobContext

        payload = {
            "path": f"apps/{self.registry_id}/release",
            "method": "POST",
            "registry_id": self.registry_id,
            "organization_id": self.org["id"],
            "app_id": "a1",
            "body": {"level": "patch"},
        }

        with (
            mock.patch.object(GithubApp, "installation", return_value=installed()),
            mock.patch.object(GithubApp, "token", return_value="ghs_app"),
        ):
            ctx = JobContext.of(payload, self.app.state.db, self.sealer)

        self.assertEqual(ctx.body["credentials"]["token"], "ghs_app")
        self.assertNotIn("username", ctx.body["credentials"])

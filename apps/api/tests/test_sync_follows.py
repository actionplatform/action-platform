"""POST /apps/{id}/sync names the repository the way its host names it now."""

from __future__ import annotations

import unittest
from dataclasses import dataclass
from unittest import mock

from action_platform.core.exception import ProviderError
from tests.test_clone_free import CloneFreeCase, TestClient


@dataclass
class RepositoryRow:
    full_name: str
    clone_url: str
    default_branch: str


@unittest.skipUnless(TestClient, "fastapi is not installed")
class SyncFollowsTest(CloneFreeCase):
    def setUp(self):
        super().setUp()
        self.host.files["platform.toml"] += (
            '\n[source_host]\nkind = "github"\nrepo = "acme/demo"\n'
        )

    def patches(self) -> list:
        return [
            *super().patches(),
            mock.patch(
                "app.services.projects.apps.inventory.remote_refs",
                side_effect=lambda url: self.host.refs,
            ),
        ]

    def sync(self) -> dict:
        res = self.client.post(
            f"/api/v1/apps/{self.registry_id}/sync", headers=self.h()
        )
        self.assertIn(res.status_code, (200, 202), res.text)

        if res.status_code == 202:
            from app.services.jobs.worker import Worker

            Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

        return self.get("")

    def source_host(self) -> dict:
        from app.repositories.configuration.config_store import ConfigStore

        return (ConfigStore(self.app.state.db).get(self.registry_id) or {})[
            "source_host"
        ]

    def test_a_renamed_repository_moves_the_url_and_the_source_host(self):
        self.host.repository = mock.Mock(
            return_value=RepositoryRow(
                full_name="acme/portal",
                clone_url="https://github.com/acme/portal.git",
                default_branch="main",
            )
        )

        body = self.sync()

        self.assertEqual(body["id"], self.registry_id)
        self.assertEqual(body["url"], "https://github.com/acme/portal.git")
        self.assertEqual(self.source_host()["repo"], "acme/portal")
        self.assertEqual(self.source_host()["kind"], "github")

    def test_an_unchanged_name_keeps_the_app_as_it_is(self):
        self.host.repository = mock.Mock(
            return_value=RepositoryRow(
                full_name="acme/demo",
                clone_url="https://github.com/acme/demo.git",
                default_branch="main",
            )
        )

        self.assertEqual(self.sync()["url"], "https://github.com/acme/demo.git")
        self.assertEqual(self.source_host()["repo"], "acme/demo")

    def test_a_host_that_fails_to_answer_never_fails_the_sync(self):
        self.host.repository = mock.Mock(side_effect=ProviderError("boom"))

        self.assertEqual(self.sync()["url"], "https://github.com/acme/demo.git")
        self.assertEqual(self.source_host()["repo"], "acme/demo")

    def test_an_app_synced_before_the_rename_answers_the_new_url(self):
        self.host.repository = mock.Mock(
            return_value=RepositoryRow(
                full_name="acme/demo",
                clone_url="https://github.com/acme/demo.git",
                default_branch="main",
            )
        )
        self.sync()
        self.host.repository.return_value = RepositoryRow(
            full_name="acme/portal",
            clone_url="https://github.com/acme/portal.git",
            default_branch="main",
        )

        self.assertEqual(self.sync()["url"], "https://github.com/acme/portal.git")
        self.assertEqual(self.source_host()["repo"], "acme/portal")

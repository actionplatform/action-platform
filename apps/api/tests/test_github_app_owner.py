"""The GitHub App's owner avatar and page from the manifest conversion: kept with the app and answered on the OAuth apps list."""

from __future__ import annotations

from alembic import command
from sqlalchemy import inspect

from action_platform.testing.fixtures import TempCase
from app.services.integrations.hosts.directory import IntegrationsDirectory
from tests.test_access import GateCase


class OAuthAppOwnerTest(GateCase):
    def store(self, **extra) -> None:
        with self.app.state.db.session() as s:
            IntegrationsDirectory(s, self.app.state.sealer).save_oauth_app(
                self.org["id"],
                "github",
                "cid",
                "sec",
                None,
                "ap",
                app_id="1",
                private_key="pem",
                **extra,
            )

    def github(self) -> dict:
        rows = self.client.get("/api/v1/oauth/apps", headers=self.h()).json()

        return next(r for r in rows if r["provider"] == "github")

    def test_owner_avatar_page_and_install_link_are_answered(self):
        self.store(
            owner_avatar_url="https://avatars.githubusercontent.com/u/9",
            html_url="https://github.com/apps/ap",
        )

        row = self.github()

        self.assertEqual(
            row["owner_avatar"], "https://avatars.githubusercontent.com/u/9"
        )
        self.assertEqual(row["html_url"], "https://github.com/apps/ap")
        self.assertEqual(
            row["install_new_url"], "https://github.com/apps/ap/installations/new"
        )

    def test_saving_the_same_app_again_keeps_the_owner_avatar(self):
        self.store(
            owner_avatar_url="https://avatars/a", html_url="https://github.com/apps/ap"
        )
        self.store()

        self.assertEqual(self.github()["owner_avatar"], "https://avatars/a")

    def test_an_app_created_before_has_no_avatar(self):
        self.store()

        row = self.github()

        self.assertIsNone(row["owner_avatar"])
        self.assertIsNone(row["html_url"])
        self.assertEqual(
            row["install_new_url"], "https://github.com/apps/ap/installations/new"
        )


class OwnerColumnsMigrationTest(TempCase):
    def setUp(self):
        super().setUp()
        from app.core.db import Database

        self.db = Database(f"sqlite:///{self.tmp_path / 'm.db'}")
        self.config = self.db.config()

    def tearDown(self):
        self.db.dispose()
        super().tearDown()

    def columns(self) -> set[str]:
        return {c["name"] for c in inspect(self.db.engine).get_columns("oauth_app")}

    def test_upgrade_adds_and_downgrade_drops_the_two_columns(self):
        command.upgrade(self.config, "0078")

        self.assertLessEqual({"owner_avatar_url", "html_url"}, self.columns())

        command.downgrade(self.config, "0077")

        self.assertFalse({"owner_avatar_url", "html_url"} & self.columns())

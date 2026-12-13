"""Installation deliveries from the GitHub App bump the installations version the page polls."""

from __future__ import annotations

import hashlib
import hmac
import json

from alembic import command
from sqlalchemy import inspect

from action_platform.testing.fixtures import TempCase
from tests.test_access import GateCase

VERSION = "/api/v1/integrations/github/installations/version"


class InstallationWebhooksTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import OAuthApp

        with self.app.state.db.session() as s:
            s.add(
                OAuthApp(
                    organization_id=self.org["id"],
                    provider="github",
                    client_id="Iv1",
                    app_id="77",
                    client_secret_encrypted=self.app.state.sealer.seal("sec"),
                    slug="ap",
                    webhook_secret_encrypted=self.app.state.sealer.seal("hook"),
                )
            )

    def send(self, event: str, payload: dict, secret: str = "hook", app_id: str = "77"):
        body = json.dumps(payload).encode()
        sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

        return self.client.post(
            "/api/v1/webhooks/github-app",
            content=body,
            headers={
                "x-github-event": event,
                "x-github-hook-installation-target-id": app_id,
                "x-hub-signature-256": sig,
                "content-type": "application/json",
            },
        )

    def version(self) -> int:
        return self.client.get(VERSION, headers=self.h()).json()["version"]

    def test_each_installation_action_bumps_the_version(self):
        deliveries = [
            ("installation", "created"),
            ("installation", "new_permissions_accepted"),
            ("installation", "suspend"),
            ("installation", "unsuspend"),
            ("installation", "deleted"),
            ("installation_repositories", "added"),
            ("installation_repositories", "removed"),
        ]

        self.assertEqual(self.version(), 0)

        for event, action in deliveries:
            res = self.send(event, {"action": action, "installation": {"id": 1}})

            self.assertEqual(res.status_code, 202, res.text)
            self.assertEqual(res.json()["queued"], [])

        self.assertEqual(self.version(), len(deliveries))

    def test_an_unhandled_action_leaves_the_version(self):
        self.send("installation", {"action": "new_permissions_requested"})

        self.assertEqual(self.version(), 0)

    def test_an_unknown_app_id_is_ignored(self):
        res = self.send("installation", {"action": "created"}, app_id="999")

        self.assertEqual(res.status_code, 404)
        self.assertEqual(self.version(), 0)

    def test_a_bad_signature_is_refused(self):
        res = self.send("installation", {"action": "created"}, secret="nope")

        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.version(), 0)


class InstallationsVersionMigrationTest(TempCase):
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

    def test_upgrade_adds_and_downgrade_drops_the_version(self):
        command.upgrade(self.config, "0079")

        self.assertIn("installations_version", self.columns())

        command.downgrade(self.config, "0078")

        self.assertNotIn("installations_version", self.columns())

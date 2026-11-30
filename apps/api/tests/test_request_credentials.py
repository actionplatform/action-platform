from __future__ import annotations

import unittest
from types import SimpleNamespace

from tests.test_access import GateCase

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipUnless(TestClient, "fastapi is not installed")
class RequestCredentialsCase(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore
        from app.services.integrations.hosts.directory import IntegrationsDirectory

        self.registry_id = self.register()
        ConfigStore(self.app.state.db).set(
            self.registry_id,
            {
                "project": {"name": "demo"},
                "source_host": {"kind": "github", "repo": "acme/private"},
                "deploy": {"targets": [{"name": "mock", "kind": "mock"}]},
            },
        )

        with self.app.state.db.session() as db:
            host = IntegrationsDirectory(db, self.app.state.sealer).add_host(
                self.org["id"], "github", "gh", "tok-private"
            )
            self.host_id = host.id

    def link(self) -> None:
        from app.core.db.models import App

        with self.app.state.db.session() as db:
            db.get(App, "a1").source_host_id = self.host_id

    def service(self):
        from app.api.dependencies.services import DeploymentsOf, get_deployments
        from app.repositories.configuration.config_store import ConfigStore
        from app.repositories.workspace.source import get_registry

        database = self.app.state.db
        registry = get_registry()

        with database.session() as db:
            return get_deployments(
                self.registry_id,
                DeploymentsOf(
                    SimpleNamespace(app=self.app),
                    db,
                    registry,
                    ConfigStore(database),
                ),
            )

    def test_dependency_carries_the_app_host_token(self):
        self.link()

        self.assertEqual(self.service().credentials.token, "tok-private")

    def test_runner_of_the_dry_run_path_gets_the_token(self):
        self.link()
        from action_platform.core.repo_view import LocalView

        tool = self.service()._tool(self.registry_id, LocalView(self.repo))

        self.assertEqual(tool.config.source_host.token, "tok-private")

    def test_app_without_a_host_stays_anonymous(self):
        self.assertIsNone(self.service().credentials)

    def test_worker_and_request_resolve_the_same_credentials(self):
        from app.core.db.models import App
        from app.services.integrations.hosts import AppHostCredentials

        self.link()
        resolver = AppHostCredentials(self.app.state.db, self.app.state.sealer)

        with self.app.state.db.session() as db:
            found = resolver.of(self.org["id"], db.get(App, "a1"))

        self.assertEqual(found, resolver.of_registry(self.registry_id))

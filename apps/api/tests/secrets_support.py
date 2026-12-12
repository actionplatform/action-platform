"""An app with scopes dev and prod, the in-memory secret backend plugged in, and the secrets routes of app `a1`."""

from __future__ import annotations

from action_platform.testing.secrets import SLUG, plug_memory_backend
from tests.roles import RoleCase

APP = "/api/v1/projects/p1/apps/a1/services"
SECRETS = APP + "/secrets"
CONNECTIONS = "/api/v1/services/secrets/connections"
VALUE = "s3cr3t-value-never-returned"


class SecretsCase(RoleCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.as_role("owner")
        self.backend = self.enterContext(plug_memory_backend())
        self.scopes("dev", "prod")

    def scopes(self, *names: str) -> None:
        from app.core.db.models.scopes import Scope

        with self.app.state.db.session() as s:
            for name in names:
                s.add(Scope(id=f"s-{name}", app_id="a1", name=name))

    def connect(self, **body):
        res = self.client.post(
            CONNECTIONS,
            json={"plugin": SLUG, "name": "Main", **body},
            headers=self.h(),
        )
        assert res.status_code == 201, res.text

        return res.json()

    def enable(self):
        res = self.client.put(APP + "/secrets", json={}, headers=self.h())
        assert res.status_code == 200, res.text

        return res.json()

    def ready(self):
        self.connect()
        self.enable()

    def create(self, name: str = "DB_URL", scopes=("dev", "prod"), value=VALUE):
        return self.client.post(
            SECRETS,
            json={"name": name, "value": value, "scopes": list(scopes)},
            headers=self.h(),
        )

    def created(self, **body) -> dict:
        res = self.create(**body)
        assert res.status_code == 201, res.text

        return res.json()

    @staticmethod
    def states(secret: dict) -> dict[str, str]:
        return {s["scope"]: s["state"] for s in secret["scopes"]}

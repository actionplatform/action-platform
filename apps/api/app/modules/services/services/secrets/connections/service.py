"""The organization's secret connections: add, change, make default, test and remove. One is the default; every secret is written through it."""

from __future__ import annotations

import json

from action_platform.core.secrets import BackendCheck
from app.core.errors import Conflict, NotFound
from app.core.shared.clock import now
from app.modules.services.models.secrets import SecretConnection
from app.modules.services.repositories.secrets import ConnectionStore
from app.modules.services.schemas.secrets import ConnectionChange, ConnectionRequest
from app.modules.services.services.secrets.connections.backends import BackendFactory
from app.modules.services.services.secrets.errors import NoDefaultConnection
from app.shared.db import DbSession

FIELDS = ("name", "account", "region", "role")


class ConnectionsService:
    def __init__(self, db: DbSession, factory: BackendFactory) -> None:
        self.store = ConnectionStore(db)
        self.factory = factory

    def of(self, organization_id: str) -> list[SecretConnection]:
        return self.store.of_organization(organization_id)

    def find(self, organization_id: str, connection_id: str) -> SecretConnection | None:
        return self.store.get(organization_id, connection_id)

    def get(self, organization_id: str, connection_id: str) -> SecretConnection:
        row = self.find(organization_id, connection_id)

        if row is None:
            raise NotFound("secret connection not found")

        return row

    def default(self, organization_id: str) -> SecretConnection:
        row = self.store.default_of(organization_id)

        if row is None:
            raise NoDefaultConnection(
                "the organization has no secret connection: add one under Connect › Secrets"
            )

        return row

    def create(
        self, organization_id: str, body: ConnectionRequest, actor: str | None
    ) -> SecretConnection:
        backend = self.factory.require(body.plugin)
        first = self.store.default_of(organization_id) is None
        row = self.store.add(organization_id, actor)
        row.plugin = body.plugin
        row.options = json.dumps(body.options, sort_keys=True)
        row.state = "untested"
        row.detail = ""
        row.is_default = False

        for field in FIELDS:
            setattr(row, field, getattr(body, field))

        row.name = body.name.strip() or backend.name or body.plugin

        if first or body.default:
            return self.store.make_default(row)

        return self.store.save(row)

    def update(
        self, organization_id: str, connection_id: str, body: ConnectionChange
    ) -> SecretConnection:
        row = self.get(organization_id, connection_id)

        for field in FIELDS:
            value = getattr(body, field)

            if value is not None:
                setattr(row, field, value)

        if body.options is not None:
            row.options = json.dumps(body.options, sort_keys=True)

        row.state = "untested"

        return self.store.save(row)

    def make_default(
        self, organization_id: str, connection_id: str
    ) -> SecretConnection:
        return self.store.make_default(self.get(organization_id, connection_id))

    def delete(self, organization_id: str, connection_id: str) -> None:
        """Refused while a secret's value lives there, and for the default while another connection could take its place."""
        row = self.get(organization_id, connection_id)

        if self.store.holds_values(row.id):
            raise Conflict(
                f"secrets still keep their values in {row.name}: delete them first"
            )

        if row.is_default and len(self.store.of_organization(organization_id)) > 1:
            raise Conflict(
                f"{row.name} is the default connection: make another one the default first"
            )

        self.store.delete(row)

    def test(
        self, organization_id: str, connection_id: str
    ) -> tuple[SecretConnection, BackendCheck]:
        """Ask the backend whether the connection works and keep its answer on the connection."""
        row = self.get(organization_id, connection_id)

        try:
            answer = self.factory.open(row).check()
        except Exception as e:
            answer = BackendCheck("error", f"{type(e).__name__}: {e}")

        row.state = answer.status
        row.detail = answer.detail
        row.checked_at = now()

        return self.store.save(row), answer

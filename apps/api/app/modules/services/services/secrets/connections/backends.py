"""The backend a connection opens: the plugin's class, built from the connection's settings."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from action_platform.core.secrets import (
    Identity,
    SecretBackend,
    SecretBackendError,
    backend_class,
    backends,
    packages,
)
from app.core.errors import NotFound, Unprocessable
from app.modules.services.models.secrets import SecretConnection
from app.modules.services.services.secrets.errors import BackendUnavailable

IdentityFor = Callable[[str], Identity | None]


def settings_of(row: SecretConnection) -> dict[str, str]:
    return {
        **options_of(row),
        "account": row.account,
        "region": row.region,
        "role": row.role,
    }


def options_of(row: SecretConnection) -> dict[str, str]:
    try:
        found = json.loads(row.options or "{}")
    except ValueError:
        return {}

    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


class BackendFactory:
    """`identity_for(organization_id)` answers what signs the platform's OIDC token for the organization, or None where nothing signs."""

    def __init__(self, identity_for: IdentityFor | None = None) -> None:
        self.identity_for = identity_for

    @staticmethod
    def installed() -> list[tuple[str, str, str]]:
        """(slug, name, package) of every installed backend."""
        shipped = packages()

        return [
            (slug, cls.name or slug, shipped.get(slug, ""))
            for slug, cls in sorted(backends().items())
        ]

    @staticmethod
    def options(plugin: str) -> list[dict[str, Any]]:
        return [o.as_dict() for o in backends()[plugin].options]

    @staticmethod
    def require(plugin: str) -> type[SecretBackend]:
        try:
            return backend_class(plugin)
        except SecretBackendError as e:
            raise Unprocessable(str(e)) from e

    @staticmethod
    def template(plugin: str) -> str:
        """The connect stack `plugin` ships, the text its connect command fetches."""
        found = backends().get(plugin)
        path = found.connect_template if found else None

        if path is None:
            raise NotFound(f"{plugin} has no connect template")

        return path.read_text(encoding="utf-8")

    def open(self, row: SecretConnection) -> SecretBackend:
        identity = self.identity_for(row.organization_id) if self.identity_for else None

        try:
            return backend_class(row.plugin)(settings_of(row), identity)
        except SecretBackendError as e:
            raise BackendUnavailable(str(e)) from e

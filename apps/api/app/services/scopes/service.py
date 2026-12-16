"""App › Scopes: the app's scopes as the platform keeps them, and the configuration the core sees with them. No scope, no deploy."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from action_platform.core.config import Config
from action_platform.core.exception import ConfigError
from action_platform.core.project_types import DEFAULT_SCOPE_KIND, scope_kind_for
from action_platform.core.scopes import (
    CRITICALITIES,
    KINDS,
    ScopeSpec,
    guarded,
    parse_scopes,
)
from action_platform.core.security import destination
from app.core.db import DbSession
from app.core.db.models import App, Scope, ScopeHealth
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared.urls import web_url
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.scopes import ScopeHealthStore, ScopeStore
from app.schemas.projects import ScopeHealthRow
from app.services.scopes.health import UNKNOWN


class ScopesService:
    def __init__(self, db: DbSession, configs: ConfigStore) -> None:
        self.db = db
        self.configs = configs
        self.store = ScopeStore(db)
        self.health_store = ScopeHealthStore(db)

    def of(self, app: App) -> list[Scope]:
        return self.store.for_app(app.id)

    def specs(self, app: App) -> list[ScopeSpec]:
        return [ScopeStore.spec_of(row) for row in self.of(app)]

    def names(self, app: App) -> list[str]:
        return [row.name for row in self.of(app)]

    def guarded(self, app: App) -> list[str]:
        """The app's scopes of criticality medium or above."""
        return [row.name for row in self.of(app) if guarded(row.criticality)]

    def update_permission(self, app: App, name: str, body: dict[str, Any]) -> str:
        """What updating scope `name` with `body` needs: project.manage when it changes the criticality, app.release otherwise."""
        row = self.get(app, name)
        criticality = body.get("criticality") or "low"

        return "project.manage" if criticality != row.criticality else "app.release"

    def get(self, app: App, name: str) -> Scope:
        row = self.store.get(app.id, name)

        if row is None:
            names = ", ".join(self.names(app)) or "none"

            raise NotFound(f"no scope {name!r} (scopes: {names})")

        return row

    def default_kind(self, app: App) -> str:
        """The kind a new scope takes when none is given: the default of the app's project type."""
        return scope_kind_for(self.configs.config_of(app.registry_id).project_type)

    def create(self, app: App, body: dict[str, Any], user_id: str | None) -> Scope:
        spec = self._spec({**body, "kind": body.get("kind") or self.default_kind(app)})

        if self.store.get(app.id, spec.name) is not None:
            raise Conflict(f"scope {spec.name!r} exists")

        return self.store.create(app.id, spec, created_by=user_id)

    def check(self, app: App, body: dict[str, Any], name: str | None = None) -> None:
        """Refuse a scope `create` (or, with `name`, `update`) would refuse, without writing it."""
        if name is None:
            spec = self._spec(
                {**body, "kind": body.get("kind") or self.default_kind(app)}
            )

            if self.store.get(app.id, spec.name) is not None:
                raise Conflict(f"scope {spec.name!r} exists")

            return

        row = self.get(app, name)
        self._spec({**body, "name": name, "kind": body.get("kind") or row.kind})

    def update(self, app: App, name: str, body: dict[str, Any]) -> Scope:
        row = self.get(app, name)
        spec = self._spec({**body, "name": name, "kind": body.get("kind") or row.kind})

        return self.store.update(row, spec)

    def health(self, app: App) -> list[ScopeHealthRow]:
        """The latest health of each scope of the app: unknown while it has no check or no result yet, never inferred from a deployment."""
        rows = self.of(app)
        found = self.health_store.for_scopes([row.id for row in rows])

        return [self._health_row(row, found.get(row.id)) for row in rows]

    @staticmethod
    def _health_row(row: Scope, result: ScopeHealth | None) -> ScopeHealthRow:
        return ScopeHealthRow(
            name=row.name,
            configured=row.health_url is not None,
            url=row.health_url,
            state=result.state if result and row.health_url else UNKNOWN,
            status_code=result.status_code if result else None,
            latency_ms=result.latency_ms if result else None,
            detail=result.detail if result else None,
            checked_at=result.checked_at if result and row.health_url else None,
        )

    def set_health_check(self, app: App, name: str, url: str | None) -> Scope:
        """Declare the URL the scope's health is probed at, or none; the result of the old URL goes with it."""
        row = self.get(app, name)

        try:
            clean = web_url(url, "health check url")
        except ValueError as e:
            raise Invalid(str(e)) from None

        if clean is not None:
            if urlsplit(clean).username is not None:
                raise Invalid("health check url must not carry credentials")

            try:
                destination.network_policy().check(clean)
            except destination.DestinationError as e:
                raise Invalid(str(e)) from e

        return self.store.set_health_url(row, clean)

    def delete(self, app: App, name: str, live: bool) -> None:
        row = self.get(app, name)

        if live:
            raise Conflict(f"a deploy to {name} is running; wait for it to finish")

        self.store.delete(row)

    def configured(self, config: Config, app: App) -> Config:
        """The core's Config with the platform's scopes in place of whatever platform.toml says."""
        config._scopes_spec = [ScopeStore.as_toml(spec) for spec in self.specs(app)]

        return config

    def _spec(self, body: dict[str, Any]) -> ScopeSpec:
        name = str(body.get("name") or "").strip()

        if not name:
            raise Invalid("name is required")

        item = {
            "name": name,
            "kind": body.get("kind") or DEFAULT_SCOPE_KIND,
            "criticality": body.get("criticality") or "low",
        }

        try:
            return parse_scopes({"scopes": [item]})[0]
        except ConfigError as e:
            raise Invalid(str(e)) from e

    @staticmethod
    def vocabulary() -> dict[str, list[str]]:
        return {"kinds": list(KINDS), "criticalities": list(CRITICALITIES)}

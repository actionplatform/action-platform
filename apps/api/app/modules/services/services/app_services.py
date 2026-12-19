"""What an app enabled: list, enable and disable a kind, and the check a kind's own routes run first."""

from __future__ import annotations

from app.core.errors import Conflict, Unprocessable
from app.modules.services.models import AppService
from app.modules.services.repositories import AppServiceStore
from app.modules.services.services.registry import (
    KINDS,
    DeployGrant,
    ServiceKind,
    kind_of,
    kinds,
)
from app.shared.db import DbSession


class ServiceDisabled(Conflict):
    code = "service_disabled"


class AppServicesService:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.store = AppServiceStore(db)

    def of_app(self, app_id: str) -> list[AppService]:
        return self.store.of_app(app_id)

    def summary(self, app_id: str, kind: str) -> dict[str, int]:
        """What the app keeps in `kind`, counted without loading it."""
        return kind_of(kind).summary(self.db, app_id)

    @staticmethod
    def available() -> list[ServiceKind]:
        return kinds()

    def enable(
        self, app_id: str, kind: str, provider: str | None, enabled_by: str | None
    ) -> AppService:
        """Turn `kind` on for the app; enabling it again answers what is there."""
        found = kind_of(kind)
        chosen = provider or found.providers[0]

        if chosen not in found.providers:
            raise Unprocessable(
                f"service {kind} has no provider {chosen!r} (providers: {', '.join(found.providers)})"
            )

        row = self.store.get(app_id, kind)

        if row is not None:
            return row

        return self.store.add(app_id, kind, chosen, enabled_by)

    def adopt(
        self, registry_id: str, kind: str, provider: str | None, actor: str | None
    ) -> None:
        """Enable `kind` on the apps of the clone `registry_id` once its platform.toml declares it under [services]; a kind the registry does not know is a template service and is left alone."""
        if kind not in KINDS:
            return

        for app_id in self.store.apps_of_registry(registry_id):
            self.enable(app_id, kind, provider, actor)

    def disable(self, app_id: str, kind: str) -> None:
        found = kind_of(kind)
        row = self.store.get(app_id, kind)

        if row is None:
            return

        found.guard(self.db, app_id)
        self.store.delete(row)

    def require(self, app_id: str, kind: str) -> AppService:
        row = self.store.get(app_id, kind)

        if row is None:
            raise ServiceDisabled(
                f"the {kind} service is not enabled on this app: `action-platform service add {kind}` or enable it under the app's Services"
            )

        return row

    def deploy_grants(
        self, organization_id: str, app_id: str, scope: str
    ) -> list[DeployGrant]:
        """What each kind the app enabled hands a deploy of it to `scope`; a kind without a deploy hook hands nothing."""
        grants: list[DeployGrant] = []

        for row in self.store.of_app(app_id):
            found = KINDS.get(row.kind)

            if found is None or found.on_deploy is None:
                continue

            grants.append(
                found.on_deploy.grant(self.db, organization_id, app_id, scope)
            )

        return grants

    def settle(self, grants: list[DeployGrant]) -> None:
        """The deploy the grants went to succeeded: each kind retires what earlier deploys were granted."""
        for grant in grants:
            hook = KINDS[grant.kind].on_deploy

            if hook is not None:
                hook.settle(self.db, grant)

    def discard(self, grants: list[DeployGrant]) -> None:
        """The deploy the grants went to failed: each kind withdraws what it granted, leaving what earlier deploys hold."""
        for grant in grants:
            hook = KINDS[grant.kind].on_deploy

            if hook is not None:
                hook.discard(self.db, grant)

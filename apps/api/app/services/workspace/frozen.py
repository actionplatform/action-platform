"""Which frozen scopes a platform.toml adopted on sync would reach: the deploy targets serving a scope a freeze holds now, and the branch protection while any scope of the app is held."""

from __future__ import annotations

from typing import Any

from app.modules.governance import FreezesService
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.projects import ProjectsRepository
from app.services.deploy_targets.guard import guarded_changes
from app.services.scopes import ScopesService


class FrozenConfig:
    def __init__(self, database: Any) -> None:
        self.database = database
        self.configs = ConfigStore(database)

    def __call__(self, registry_id: str, before: dict, after: dict) -> list[str]:
        held: set[str] = set()

        with self.database.session() as db:
            freezes = FreezesService(db)
            scopes = ScopesService(db, self.configs)

            for app, organization_id in ProjectsRepository(db).apps_of_registry(
                registry_id
            ):
                holds = freezes.holding(app, organization_id, scopes.of(app))

                if not holds:
                    continue

                if _protection(before) != _protection(after):
                    held |= set(holds)

                held |= set(guarded_changes(list(holds), before, after, runtime=False))

        return sorted(held)


def _protection(config: dict) -> Any:
    return (config.get("gitflow") or {}).get("protection")

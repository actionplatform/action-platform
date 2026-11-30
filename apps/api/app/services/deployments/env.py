"""What the platform tells a deploy target that the repository need not: the app's `org/project/app`, its repository without credentials and, per plugin, the options of its one connection — `AP_APP`, `AP_REPOSITORY`, `AP_<SLUG>_<KEY>` — the organization's own, or the platform's when `AP_PLATFORM_CONNECTIONS` grants it."""

from __future__ import annotations

from action_platform.core.exception import ConfigError
from action_platform.core.security.redact import without_credentials
from action_platform.runtime.settings import settings
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization
from app.repositories.integrations import PluginOptionStore
from app.repositories.projects import ProjectsRepository
from app.services.integrations.plugins.connections import (
    ConnectionGuard,
    SharedConnections,
    env_name,
    owner_of,
)
from app.services.integrations.plugins.options import decode


class DeployEnv:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None = None,
        policy: SharedConnections | None = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.policy = policy

    def for_app(
        self, organization: Organization | None, app: App | None
    ) -> dict[str, str]:
        return dict(self.connections(organization, app).env)

    def of_registry(self, registry_id: str) -> ConnectionGuard:
        with self.database.session() as db:
            app, _, organization = ProjectsRepository(db).placement(registry_id)

        return self.connections(organization, app)

    def connections(
        self, organization: Organization | None, app: App | None
    ) -> ConnectionGuard:
        """The deploy environment of `app` and the guard its targets pass: nothing from another organization, nothing from the platform the policy does not grant."""
        policy = self.policy or SharedConnections.from_settings()

        if organization is None or app is None:
            return ConnectionGuard({}, False)

        with self.database.session() as db:
            projects = ProjectsRepository(db)
            project = projects.project_of(app)
            repository = without_credentials(projects.repository_url(app))

            if project is None or project.organization_id != organization.id:
                raise ConfigError(
                    f"app {app.name} does not belong to organization {organization.slug}"
                )

            options = PluginOptionStore(db)
            slugs = options.plugins_of({"", organization.id})
            rows = []

            for slug in sorted(slugs):
                owner = owner_of(db, slug, organization.id, policy)

                if owner is not None:
                    rows += options.of_owner(slug, owner)

        env = {
            "AP_APP": f"{organization.slug}/{project.slug}/{app.name}",
        }

        if repository:
            env["AP_REPOSITORY"] = repository

        if settings.api.public_url:
            env["AP_PUBLIC_URL"] = settings.api.public_url

        for row in rows:
            value = decode(row.value, self.sealer)

            if isinstance(value, str | int | float) and not isinstance(value, bool):
                env[env_name(row.plugin, row.key)] = str(value)

        return ConnectionGuard(env, policy.allows(organization))

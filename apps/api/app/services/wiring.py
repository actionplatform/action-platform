"""The services a request or a process builds on the registry of apps and the configuration store this process runs on."""

from __future__ import annotations

from typing import Any

from action_platform.core.exception import ActionPlatformError
from app.core.db import DbSession
from app.core.shared.urls import GitUrl
from app.repositories.configuration.config_store import ConfigStore, use_freezes
from app.repositories.workspace.source import configure_registry, get_registry
from app.services.activity.back_merge import BackMergeService
from app.services.activity.flow import FlowService
from app.services.ai_fix import AiFix
from app.services.configuration.change_runs import ChangeRunService
from app.services.configuration.commit import CommitService
from app.services.configuration.service import ConfigurationService
from app.services.deploy_targets import DeployTargetsService, RuntimeService
from app.services.deployments import (
    AppCiRunners,
    AppIdentity,
    DeployEnv,
    DeploymentsService,
    NameMigration,
)
from app.services.integrations.hosts import AppHostCredentials
from app.services.integrations.webhooks import Webhooks
from app.services.jobs import JobQueue
from app.services.organization.removal import OrganizationRemoval
from app.services.projects.apps import AppService
from app.services.projects.branches import BranchesService
from app.services.projects.context_prompt import ProjectContext
from app.services.projects.organization_import import ImportGateway
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.releases import ReleaseNotesService, ReleasesService
from app.services.scopes import ScopesService
from app.services.workspace.app_context import AppContext
from app.services.workspace.frozen import FrozenConfig
from app.services.workspace.snapshot import SnapshotService
from app.services.workspace.state import GitStateService


def start_registry(database: Any) -> None:
    """Open the registry of apps on `database` for this process."""
    get_registry.cache_clear()
    configure_registry(database)
    use_freezes(FrozenConfig(database))


def forget_registry() -> None:
    get_registry.cache_clear()


def repository_of(registry_id: str) -> str | None:
    """The `owner/name` of the app's repository; None when the platform does not know the app or its URL names no repository."""
    try:
        return GitUrl(get_registry().get(registry_id).url).repo
    except ActionPlatformError:
        return None


class Wiring:
    def __init__(self, database: Any, sealer: Any, public_url: str) -> None:
        self.database = database
        self.sealer = sealer
        self.public_url = public_url
        self.registry = get_registry()
        self.configs = ConfigStore(self.registry.store.database)

    def apps(self) -> AppService:
        return AppService(self.registry, self.configs)

    def snapshot(self) -> SnapshotService:
        return SnapshotService(self.registry, self.configs)

    def git_state(self) -> GitStateService:
        return GitStateService(self.registry)

    def app_context(self) -> AppContext:
        return AppContext(self.registry, self.configs)

    def flow(self) -> FlowService:
        return FlowService(self.registry, self.configs)

    def commits(self) -> CommitService:
        return CommitService(self.registry, self.configs)

    def configuration(self) -> ConfigurationService:
        return ConfigurationService(self.registry, self.configs)

    def releases(self) -> ReleasesService:
        return ReleasesService(
            self.registry,
            configs=self.configs,
            identities=AppIdentity(
                self.database, self.sealer, self.public_url
            ).of_registry,
        )

    def deployments(
        self, db: DbSession, registry_id: str, prefix: str | None = None
    ) -> DeploymentsService:
        """The deployments of the app; its AWS names signed with `prefix` when given."""
        guard = DeployEnv(self.database, self.sealer).of_registry(registry_id)

        return DeploymentsService(
            self.registry,
            identity=AppIdentity(
                self.database, self.sealer, self.public_url
            ).of_registry(registry_id, prefix=prefix),
            env=dict(guard.env),
            configs=self.configs,
            credentials=AppHostCredentials(self.database, self.sealer).of_registry(
                registry_id
            ),
            ci=AppCiRunners(db, self.sealer).of_registry(registry_id),
            guard=guard,
        )

    def name_migration(self, db: DbSession, registry_id: str) -> NameMigration:
        return NameMigration(
            self.database,
            self.sealer,
            self.configs,
            lambda prefix: self.deployments(db, registry_id, prefix),
        )

    def import_gateway(self, writes: ImportDirectory, queue: JobQueue) -> ImportGateway:
        return ImportGateway(writes, self.registry, queue)

    def scopes(self, db: DbSession) -> ScopesService:
        return ScopesService(db, self.configs)

    def deploy_targets(self, db: DbSession) -> DeployTargetsService:
        return DeployTargetsService(self.registry, self.configs, db)

    def runtime(self) -> RuntimeService:
        return RuntimeService(
            self.registry,
            self.configs,
            AppHostCredentials(self.database, self.sealer).of_registry,
        )

    def change_runs(self, db: DbSession, queue: JobQueue) -> ChangeRunService:
        return ChangeRunService(
            db, self.database, self.sealer, self.registry, queue, self.configs
        )

    def back_merge(self, queue: JobQueue) -> BackMergeService:
        return BackMergeService(self.database, self.sealer, self.registry, queue)

    def branches(self) -> BranchesService:
        return BranchesService(self.database, self.sealer)

    def release_notes(self) -> ReleaseNotesService:
        return ReleaseNotesService(self.database, self.sealer, self.registry)

    def organization_removal(self, db: DbSession) -> OrganizationRemoval:
        return OrganizationRemoval(db, self.sealer, self.registry)

    def webhooks(self, db: DbSession, queue: JobQueue) -> Webhooks:
        return Webhooks(db, self.sealer, self.registry, queue)

    def project_context(self, db: DbSession) -> ProjectContext:
        return ProjectContext(db, self.configs)

    def ai_fix(self, queue: JobQueue) -> AiFix:
        return AiFix(self.database, self.sealer, self.registry, queue=queue)

"""FastAPI dependencies that build a service for the request."""

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.core.db.database import within
from app.services.activity.back_merge import BackMergeService
from app.services.activity.flow import FlowService
from app.services.activity.imports import ImportPages
from app.services.ai import AiSettingsService
from app.services.ai_fix import AiFix
from app.services.auth.service import AuthService
from app.services.ci import CiActivity, CiService, Pipelines
from app.services.configuration.change_runs import ChangeRunService
from app.services.configuration.commit import CommitService
from app.services.configuration.service import ConfigurationService
from app.services.configuration.store import ConfigStore
from app.services.deploy_targets import DeployTargetsService
from app.services.deployments import (
    AppCiRunners,
    AppIdentity,
    DeployEnv,
    DeploymentRecords,
    DeploymentsService,
)
from app.services.integrations.connections import (
    ConnectionProviders,
    connection_providers,
)
from app.services.integrations.hosts import (
    AppHostCredentials,
    HostProviders,
    OAuthState,
    host_providers,
)
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.plugins import ConnectionChecks, PluginManager
from app.services.integrations.webhooks import Webhooks
from app.services.jobs import JobQueue
from app.services.organization import InvitationSender, OrganizationDirectory
from app.services.organization.removal import OrganizationRemoval
from app.services.projects.apps import AppService
from app.services.projects.context_prompt import ProjectContext
from app.services.projects.directory import ProjectDirectory
from app.services.projects.organization_import import ImportGateway
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.projects.service import ProjectService
from app.services.projects.view import ProjectView
from app.services.protection import ProtectionService
from app.services.releases import ReleaseNotesService, ReleasesService
from app.services.scopes import ScopesService
from app.services.workspace.app_context import AppContext
from app.services.workspace.registry import Registry, get_registry
from app.services.workspace.snapshot import SnapshotService
from app.services.workspace.state import GitStateService


def get_db(request: Request) -> Iterator[DbSession]:
    database = request.app.state.db

    if database is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    with database.session() as session:
        yield session


def get_organization_directory(
    request: Request, db: DbSession = Depends(get_db)
) -> OrganizationDirectory:
    return OrganizationDirectory(db, request.app.state.sealer)


def get_project_directory(
    request: Request, db: DbSession = Depends(get_db)
) -> ProjectDirectory:
    return ProjectDirectory(db, request.app.state.sealer)


def get_host_providers() -> HostProviders:
    return host_providers()


def get_connection_providers() -> ConnectionProviders:
    return connection_providers()


def get_integrations(
    request: Request,
    db: DbSession = Depends(get_db),
    providers: HostProviders = Depends(get_host_providers),
) -> IntegrationsDirectory:
    return IntegrationsDirectory(db, request.app.state.sealer, providers)


def get_auth(
    request: Request, db: DbSession = Depends(get_db)
) -> Iterator[AuthService]:
    secrets = request.app.state.secrets

    if secrets is None:
        raise HTTPException(503, "auth is not configured: set AP_AUTH_SECRET")

    yield AuthService(db, secrets, request.app.state.verification_uri)


def get_plugins(request: Request) -> PluginManager:
    if request.app.state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return PluginManager(request.app.state.db, request.app.state.sealer)


def get_connection_checks(request: Request) -> ConnectionChecks:
    state = request.app.state

    if state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return ConnectionChecks(state.db, state.sealer, state.public_url)


def get_queue(request: Request) -> JobQueue:
    if request.app.state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return JobQueue(request.app.state.db)


def get_invitation_sender(request: Request) -> InvitationSender:
    state = request.app.state

    return InvitationSender(state.mailer, state.public_url, state.google is not None)


def get_state_signer(request: Request) -> OAuthState:
    return OAuthState(request.app.state.secrets)


def get_config_store(registry: Registry = Depends(get_registry)) -> ConfigStore:
    return ConfigStore(registry.store.database)


def get_app_service(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> AppService:
    return AppService(registry, configs)


def get_snapshot(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> SnapshotService:
    return SnapshotService(registry, configs)


def get_git_state(registry: Registry = Depends(get_registry)) -> GitStateService:
    return GitStateService(registry)


def get_releases(
    request: Request,
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> ReleasesService:
    state = request.app.state

    return ReleasesService(
        registry,
        configs=configs,
        identities=AppIdentity(state.db, state.sealer, state.public_url).of_registry,
    )


class DeploymentsOf:
    def __init__(
        self,
        request: Request,
        db: DbSession,
        registry: Registry,
        configs: ConfigStore,
    ) -> None:
        self.state = request.app.state
        self.db = db
        self.registry = registry
        self.configs = configs

    def __call__(self, registry_id: str) -> DeploymentsService:
        state = self.state
        guard = DeployEnv(state.db, state.sealer).of_registry(registry_id)

        return DeploymentsService(
            self.registry,
            identity=AppIdentity(state.db, state.sealer, state.public_url).of_registry(
                registry_id
            ),
            env=dict(guard.env),
            configs=self.configs,
            credentials=AppHostCredentials(state.db, state.sealer).of_registry(
                registry_id
            ),
            ci=AppCiRunners(self.db, state.sealer).of_registry(registry_id),
            guard=guard,
        )


def get_deployments_of(
    request: Request,
    db: DbSession = Depends(get_db),
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> DeploymentsOf:
    return DeploymentsOf(request, db, registry, configs)


def get_deployments(
    id: str, deployments: DeploymentsOf = Depends(get_deployments_of)
) -> DeploymentsService:
    return deployments(id)


def get_app_context(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> AppContext:
    return AppContext(registry, configs)


def get_ci(
    request: Request,
    db: DbSession = Depends(get_db),
    context: AppContext = Depends(get_app_context),
) -> CiService:
    return CiService(db, request.app.state.sealer, context)


def get_pipelines(
    ci: CiService = Depends(get_ci),
    context: AppContext = Depends(get_app_context),
) -> Pipelines:
    return Pipelines(ci, context)


def get_ci_activity(
    pipelines: Pipelines = Depends(get_pipelines),
    projects: ProjectDirectory = Depends(get_project_directory),
) -> CiActivity:
    return CiActivity(pipelines, projects)


def get_protection(
    request: Request,
    db: DbSession = Depends(get_db),
    context: AppContext = Depends(get_app_context),
) -> ProtectionService:
    return ProtectionService(within(db), request.app.state.sealer, context)


def get_deployment_records(
    request: Request,
    db: DbSession = Depends(get_db),
    context: AppContext = Depends(get_app_context),
) -> DeploymentRecords:
    return DeploymentRecords(db, request.app.state.sealer, context)


def get_flow(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> FlowService:
    return FlowService(registry, configs)


def get_commits(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> CommitService:
    return CommitService(registry, configs)


def get_configuration(
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> ConfigurationService:
    return ConfigurationService(registry, configs)


def get_import_directory(
    request: Request, db: DbSession = Depends(get_db)
) -> ImportDirectory:
    return ImportDirectory(db, request.app.state.sealer)


def get_projects(
    writes: ImportDirectory = Depends(get_import_directory),
    apps: AppService = Depends(get_app_service),
) -> ProjectService:
    return ProjectService(writes, apps)


def get_project_view(
    directory: ProjectDirectory = Depends(get_project_directory),
    queue: JobQueue = Depends(get_queue),
) -> ProjectView:
    return ProjectView(directory, queue)


def get_import_gateway(
    writes: ImportDirectory = Depends(get_import_directory),
    queue: JobQueue = Depends(get_queue),
    registry: Registry = Depends(get_registry),
) -> ImportGateway:
    return ImportGateway(writes, registry, queue)


def get_scopes(
    db: DbSession = Depends(get_db),
    configs: ConfigStore = Depends(get_config_store),
) -> ScopesService:
    return ScopesService(db, configs)


def get_deploy_targets(
    db: DbSession = Depends(get_db),
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> DeployTargetsService:
    return DeployTargetsService(registry, configs, db)


def get_change_runs(
    request: Request,
    queue: JobQueue = Depends(get_queue),
    db: DbSession = Depends(get_db),
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> ChangeRunService:
    return ChangeRunService(
        db, request.app.state.db, request.app.state.sealer, registry, queue, configs
    )


def get_back_merge(
    request: Request,
    queue: JobQueue = Depends(get_queue),
    registry: Registry = Depends(get_registry),
) -> BackMergeService:
    return BackMergeService(
        request.app.state.db, request.app.state.sealer, registry, queue
    )


def get_release_notes(
    request: Request, registry: Registry = Depends(get_registry)
) -> ReleaseNotesService:
    return ReleaseNotesService(request.app.state.db, request.app.state.sealer, registry)


def get_organization_removal(
    request: Request,
    db: DbSession = Depends(get_db),
    registry: Registry = Depends(get_registry),
) -> OrganizationRemoval:
    return OrganizationRemoval(db, request.app.state.sealer, registry)


def get_webhooks(
    request: Request,
    db: DbSession = Depends(get_db),
    queue: JobQueue = Depends(get_queue),
    registry: Registry = Depends(get_registry),
) -> Webhooks:
    return Webhooks(db, request.app.state.sealer, registry, queue)


def get_project_context(
    db: DbSession = Depends(get_db),
    configs: ConfigStore = Depends(get_config_store),
) -> ProjectContext:
    return ProjectContext(db, configs)


def get_ai_settings(
    request: Request, db: DbSession = Depends(get_db)
) -> AiSettingsService:
    return AiSettingsService.on(db, request.app.state.sealer)


def get_import_pages(db: DbSession = Depends(get_db)) -> ImportPages:
    return ImportPages(db)


def get_ai_fix(
    request: Request,
    queue: JobQueue = Depends(get_queue),
    registry: Registry = Depends(get_registry),
) -> AiFix:
    return AiFix(request.app.state.db, request.app.state.sealer, registry, queue=queue)

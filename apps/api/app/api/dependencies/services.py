"""FastAPI dependencies that build a service for the request."""

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.core.db.database import within
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.organization import OrganizationRepository
from app.repositories.projects import ProjectsRepository
from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import get_registry
from app.services.activity.flow import FlowService
from app.services.auth.service import AuthService
from app.services.ci import CiActivity, CiService, Pipelines
from app.services.configuration.commit import CommitService
from app.services.configuration.service import ConfigurationService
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
from app.services.jobs import JobQueue
from app.services.organization import InvitationSender
from app.services.projects.apps import AppService
from app.services.projects.organization_import import ImportGateway
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.projects.service import ProjectService
from app.services.projects.view import ProjectView
from app.services.protection import ProtectionService
from app.services.releases import ReleasesService
from app.services.workspace.app_context import AppContext
from app.services.workspace.snapshot import SnapshotService
from app.services.workspace.state import GitStateService


def get_db(request: Request) -> Iterator[DbSession]:
    database = request.app.state.db

    if database is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    with database.session() as session:
        yield session


def get_organization_repository(
    request: Request, db: DbSession = Depends(get_db)
) -> OrganizationRepository:
    return OrganizationRepository(db, request.app.state.sealer)


def get_projects_repository(
    request: Request, db: DbSession = Depends(get_db)
) -> ProjectsRepository:
    return ProjectsRepository(db, request.app.state.sealer)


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


def get_deployments(
    id: str,
    request: Request,
    db: DbSession = Depends(get_db),
    registry: Registry = Depends(get_registry),
    configs: ConfigStore = Depends(get_config_store),
) -> DeploymentsService:
    guard = DeployEnv(request.app.state.db, request.app.state.sealer).of_registry(id)

    state = request.app.state

    return DeploymentsService(
        registry,
        identity=AppIdentity(state.db, state.sealer, state.public_url).of_registry(id),
        env=dict(guard.env),
        configs=configs,
        credentials=AppHostCredentials(
            request.app.state.db, request.app.state.sealer
        ).of_registry(id),
        ci=AppCiRunners(db, request.app.state.sealer).of_registry(id),
        guard=guard,
    )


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
    projects: ProjectsRepository = Depends(get_projects_repository),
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
    directory: ProjectsRepository = Depends(get_projects_repository),
    queue: JobQueue = Depends(get_queue),
) -> ProjectView:
    return ProjectView(directory, queue)


def get_import_gateway(
    writes: ImportDirectory = Depends(get_import_directory),
    queue: JobQueue = Depends(get_queue),
    registry: Registry = Depends(get_registry),
) -> ImportGateway:
    return ImportGateway(writes, registry, queue)

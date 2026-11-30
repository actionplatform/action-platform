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
from app.services.approvals import ApprovalRequests, PolicyService
from app.services.auth.service import AuthService
from app.services.ci import CiActivity, CiService, Pipelines
from app.services.configuration.change_runs import ChangeRunService
from app.services.configuration.commit import CommitService
from app.services.configuration.service import ConfigurationService
from app.services.deploy_targets import DeployTargetsService, RuntimeService
from app.services.deployments import (
    DeploymentRecords,
    DeploymentsService,
    NameMigration,
)
from app.services.freezes import CalendarService, FreezesService
from app.services.integrations.connections import (
    ConnectionProviders,
    connection_providers,
)
from app.services.integrations.hosts import HostProviders, OAuthState, host_providers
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
from app.services.wiring import Wiring
from app.services.workspace.app_context import AppContext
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


def get_approval_requests(request: Request) -> ApprovalRequests:
    if request.app.state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return ApprovalRequests(request.app.state.db, JobQueue(request.app.state.db))


def get_queue(request: Request) -> JobQueue:
    if request.app.state.db is None:
        raise HTTPException(503, "no database configured: set AP_DATABASE_URL")

    return JobQueue(request.app.state.db)


def get_invitation_sender(request: Request) -> InvitationSender:
    state = request.app.state

    return InvitationSender(state.mailer, state.public_url, state.google is not None)


def get_state_signer(request: Request) -> OAuthState:
    return OAuthState(request.app.state.secrets)


def get_wiring(request: Request) -> Wiring:
    state = request.app.state

    return Wiring(state.db, state.sealer, state.public_url)


def get_app_service(wiring: Wiring = Depends(get_wiring)) -> AppService:
    return wiring.apps()


def get_snapshot(wiring: Wiring = Depends(get_wiring)) -> SnapshotService:
    return wiring.snapshot()


def get_git_state(wiring: Wiring = Depends(get_wiring)) -> GitStateService:
    return wiring.git_state()


def get_releases(wiring: Wiring = Depends(get_wiring)) -> ReleasesService:
    return wiring.releases()


class DeploymentsOf:
    def __init__(self, wiring: Wiring, db: DbSession) -> None:
        self.wiring = wiring
        self.db = db

    def __call__(self, registry_id: str) -> DeploymentsService:
        return self.wiring.deployments(self.db, registry_id)


def get_deployments_of(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> DeploymentsOf:
    return DeploymentsOf(wiring, db)


class NameMigrationsOf:
    def __init__(self, wiring: Wiring, db: DbSession) -> None:
        self.wiring = wiring
        self.db = db

    def __call__(self, registry_id: str) -> NameMigration:
        return self.wiring.name_migration(self.db, registry_id)


def get_name_migrations(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> NameMigrationsOf:
    return NameMigrationsOf(wiring, db)


def get_deployments(
    id: str, deployments: DeploymentsOf = Depends(get_deployments_of)
) -> DeploymentsService:
    return deployments(id)


def get_app_context(wiring: Wiring = Depends(get_wiring)) -> AppContext:
    return wiring.app_context()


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


def get_flow(wiring: Wiring = Depends(get_wiring)) -> FlowService:
    return wiring.flow()


def get_commits(wiring: Wiring = Depends(get_wiring)) -> CommitService:
    return wiring.commits()


def get_configuration(wiring: Wiring = Depends(get_wiring)) -> ConfigurationService:
    return wiring.configuration()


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
    wiring: Wiring = Depends(get_wiring),
) -> ImportGateway:
    return wiring.import_gateway(writes, queue)


def get_scopes(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> ScopesService:
    return wiring.scopes(db)


def get_deploy_targets(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> DeployTargetsService:
    return wiring.deploy_targets(db)


def get_runtime(wiring: Wiring = Depends(get_wiring)) -> RuntimeService:
    return wiring.runtime()


def get_change_runs(
    queue: JobQueue = Depends(get_queue),
    db: DbSession = Depends(get_db),
    wiring: Wiring = Depends(get_wiring),
) -> ChangeRunService:
    return wiring.change_runs(db, queue)


def get_back_merge(
    queue: JobQueue = Depends(get_queue), wiring: Wiring = Depends(get_wiring)
) -> BackMergeService:
    return wiring.back_merge(queue)


def get_release_notes(wiring: Wiring = Depends(get_wiring)) -> ReleaseNotesService:
    return wiring.release_notes()


def get_organization_removal(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> OrganizationRemoval:
    return wiring.organization_removal(db)


def get_webhooks(
    db: DbSession = Depends(get_db),
    queue: JobQueue = Depends(get_queue),
    wiring: Wiring = Depends(get_wiring),
) -> Webhooks:
    return wiring.webhooks(db, queue)


def get_project_context(
    db: DbSession = Depends(get_db), wiring: Wiring = Depends(get_wiring)
) -> ProjectContext:
    return wiring.project_context(db)


def get_ai_settings(
    request: Request, db: DbSession = Depends(get_db)
) -> AiSettingsService:
    return AiSettingsService.on(db, request.app.state.sealer)


def get_import_pages(db: DbSession = Depends(get_db)) -> ImportPages:
    return ImportPages(db)


def get_ai_fix(
    queue: JobQueue = Depends(get_queue), wiring: Wiring = Depends(get_wiring)
) -> AiFix:
    return wiring.ai_fix(queue)


def get_approval_policies(db: DbSession = Depends(get_db)) -> PolicyService:
    return PolicyService(db)


def get_freezes(db: DbSession = Depends(get_db)) -> FreezesService:
    return FreezesService(db)


def get_calendar(db: DbSession = Depends(get_db)) -> CalendarService:
    return CalendarService(db)

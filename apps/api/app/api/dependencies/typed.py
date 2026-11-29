"""The dependencies as parameter types, so a route declares what it needs and nothing else."""

from typing import Annotated

from fastapi import Depends, Header, Query, Request
from sqlalchemy.orm import Session as DbSession

from app.api.dependencies.access import get_caller, org_of, requested_org
from app.api.dependencies.services import (
    get_app_service,
    get_auth,
    get_ci,
    get_ci_activity,
    get_commits,
    get_configuration,
    get_connection_checks,
    get_connection_providers,
    get_db,
    get_deployment_records,
    get_deployments,
    get_flow,
    get_git_state,
    get_host_providers,
    get_import_gateway,
    get_integrations,
    get_invitation_sender,
    get_organization_repository,
    get_pipelines,
    get_plugins,
    get_project_view,
    get_projects,
    get_projects_repository,
    get_protection,
    get_queue,
    get_releases,
    get_snapshot,
    get_state_signer,
)
from app.core.db.models import Organization
from app.repositories.organization import OrganizationRepository
from app.repositories.projects import ProjectsRepository
from app.services.access.caller import Caller
from app.services.activity.flow import FlowService
from app.services.auth.service import AuthService
from app.services.ci import CiActivity, CiService, Pipelines
from app.services.configuration.commit import CommitService
from app.services.configuration.service import ConfigurationService
from app.services.deployments import DeploymentRecords, DeploymentsService
from app.services.integrations.connections import ConnectionProviders
from app.services.integrations.hosts import HostProviders, OAuthState
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.plugins import ConnectionChecks, PluginManager
from app.services.jobs import JobQueue
from app.services.organization import InvitationSender
from app.services.projects.apps import AppService
from app.services.projects.organization_import import ImportGateway
from app.services.projects.service import ProjectService
from app.services.projects.view import ProjectView
from app.services.protection import ProtectionService
from app.services.releases import ReleasesService
from app.services.workspace.snapshot import SnapshotService
from app.services.workspace.state import GitStateService

CallerDep = Annotated[Caller, Depends(get_caller)]
DbDep = Annotated[DbSession, Depends(get_db)]
InvitationSenderDep = Annotated[InvitationSender, Depends(get_invitation_sender)]
OrganizationRepoDep = Annotated[
    OrganizationRepository, Depends(get_organization_repository)
]
ProjectsRepoDep = Annotated[ProjectsRepository, Depends(get_projects_repository)]
IntegrationsDep = Annotated[IntegrationsDirectory, Depends(get_integrations)]
HostProvidersDep = Annotated[HostProviders, Depends(get_host_providers)]
ConnectionProvidersDep = Annotated[
    ConnectionProviders, Depends(get_connection_providers)
]
AuthDep = Annotated[AuthService, Depends(get_auth)]
QueueDep = Annotated[JobQueue, Depends(get_queue)]
PluginsDep = Annotated[PluginManager, Depends(get_plugins)]
ConnectionChecksDep = Annotated[ConnectionChecks, Depends(get_connection_checks)]
SignerDep = Annotated[OAuthState, Depends(get_state_signer)]
AppsDep = Annotated[AppService, Depends(get_app_service)]
ProjectsDep = Annotated[ProjectService, Depends(get_projects)]
ProjectViewDep = Annotated[ProjectView, Depends(get_project_view)]
ImportsDep = Annotated[ImportGateway, Depends(get_import_gateway)]
SnapshotDep = Annotated[SnapshotService, Depends(get_snapshot)]
GitStateDep = Annotated[GitStateService, Depends(get_git_state)]
ReleasesDep = Annotated[ReleasesService, Depends(get_releases)]
DeploymentsDep = Annotated[DeploymentsService, Depends(get_deployments)]
CiDep = Annotated[CiService, Depends(get_ci)]
PipelinesDep = Annotated[Pipelines, Depends(get_pipelines)]
CiActivityDep = Annotated[CiActivity, Depends(get_ci_activity)]
ProtectionDep = Annotated[ProtectionService, Depends(get_protection)]
DeploymentRecordsDep = Annotated[DeploymentRecords, Depends(get_deployment_records)]
FlowDep = Annotated[FlowService, Depends(get_flow)]
ConfigurationDep = Annotated[ConfigurationService, Depends(get_configuration)]
CommitsDep = Annotated[CommitService, Depends(get_commits)]
OrganizationHeader = Annotated[str | None, Header(alias="X-Organization")]
LegacyOrganizationQuery = Annotated[
    str | None, Query(alias="organization", include_in_schema=False)
]


def current_org(
    request: Request,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    x_organization: OrganizationHeader = None,
) -> Organization:
    """The organization the header names, else the caller's own; for a token that spans every organization, the one holding the path's project when the header is absent."""
    project_id = request.path_params.get("project_id")

    if requested_org(caller, x_organization, None) is None and project_id:
        found = holder_of(caller, writes, str(project_id))

        if found is not None:
            return found

    return org_of(caller, x_organization)


def holder_of(
    caller: Caller, writes: ProjectsRepository, project_id: str
) -> Organization | None:
    """The one organization of the caller with the project `project_id`; None when none or several have it."""
    found = [
        org
        for org, _ in caller.organizations
        if writes.project(org.id, project_id) is not None
    ]

    return found[0] if len(found) == 1 else None


OrgDep = Annotated[Organization, Depends(current_org)]

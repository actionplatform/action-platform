"""Projects: listing, creation, team assignment, deletion."""

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import (
    CallerDep,
    DbDep,
    LegacyOrganizationQuery,
    OrganizationHeader,
    OrgDep,
    ProjectsDep,
    ProjectsRepoDep,
    ProjectViewDep,
    QueueDep,
    allowed,
    brief_answer,
    manageable,
    project_of,
    requested_org,
    required_org,
)
from app.api.dependencies.services import get_config_store
from app.repositories.configuration.config_store import ConfigStore
from app.schemas import common, projects as schemas
from app.schemas.briefs import BriefView
from app.schemas.common import Page, paged
from app.services.access.job_dispatcher import JobDispatcher
from app.services.projects.context_prompt import ProjectContext

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/projects")
def projects(
    caller: CallerDep,
    view: ProjectViewDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.ProjectRow] | Page[schemas.ProjectRow]:
    org = requested_org(caller, x_organization, organization)

    if org is None:
        return paged(view.across(caller), page, per)

    return paged(view.rows(caller, org), page, per)


@router.get(
    "/projects/{project_id}/context/prompt",
    response_model=BriefView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def project_context_prompt(
    project_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
    configs: ConfigStore = Depends(get_config_store),
):
    """A self-contained Markdown brief to start work on the project: its apps with type, stack and repository, how they relate, what runs where, open vulnerabilities per app, recent activity and the git-flow rules; only the apps within the caller's reach. text/markdown, or `{markdown}` when the caller accepts JSON."""
    project = project_of(writes, org, project_id)
    apps = [
        a for a in writes.apps_of(project.id) if caller.within_reach(a.id, project.id)
    ]
    markdown = ProjectContext(db, configs).build(project, apps)

    return brief_answer(request, markdown, BriefView)


@router.post("/projects", status_code=201)
def create_project(
    body: schemas.CreateProjectRequest,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Created:
    org = required_org(caller, x_organization, None)
    manageable(caller, org, "projects")
    project = directory.create_project(org.id, body.name, body.description or "")

    return common.Created(id=project.id, name=project.name, slug=project.slug)


@router.put("/projects/{project_id}/team")
def set_project_team(
    project_id: str,
    body: schemas.ProjectTeam,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    org = required_org(caller, x_organization, None)
    manageable(caller, org, "projects/team")
    directory.assign_project_team(org.id, project_id, body.team_id or None)

    return common.Ok()


@router.post("/projects/team", include_in_schema=False)
def assign_project_team(
    body: schemas.ProjectTeamRequest,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok:
    return set_project_team(
        body.project_id,
        schemas.ProjectTeam(team_id=body.team_id),
        caller,
        directory,
        x_organization,
    )


@router.delete(
    "/projects/{project_id}",
    response_model=common.Removed,
    responses={202: {"model": common.Removed}},
)
def delete_project(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    projects: ProjectsDep,
    queue: QueueDep,
    response: Response,
    repositories: bool = False,
    cloud: bool = False,
) -> common.Removed:
    """`cloud` tears every app's deploy stacks down first, on the worker; the project leaves the platform when that job is done (202 with the job id)."""
    allowed(caller, org, "project.manage")
    project = project_of(writes, org, project_id)

    if cloud:
        allowed(caller, org, "app.release", whole_org=False)
        response.status_code = 202

        return common.Removed(
            job=JobDispatcher(queue).destroy_project(org, project, caller, repositories)
        )

    removed, deleted = projects.delete(org, project, repositories)

    return common.Removed(removed=removed, repositories=deleted)

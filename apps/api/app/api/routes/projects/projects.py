"""Projects: listing, creation, team assignment, deletion."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from action_platform.core.access import can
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
    permitted,
    project_of,
    requested_org,
    required_org,
)
from app.api.dependencies.services import get_config_store
from app.repositories.configuration.config_store import ConfigStore
from app.schemas import common, projects as schemas
from app.schemas.briefs import BriefView
from app.schemas.common import Page, answered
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

    found = (
        view.across(caller, page, per)
        if org is None
        else view.rows(caller, org, page, per)
    )

    return answered(found, page)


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
    project = project_of(writes, caller, org, project_id)
    apps = [a for a in writes.apps_of(project.id) if caller.reaches(project, a.id)]
    markdown = ProjectContext(db, configs).build(project, apps)

    return brief_answer(request, markdown, BriefView)


def owning_team(
    caller: CallerDep, directory: ProjectsRepoDep, org, team_id: str | None
) -> str | None:
    """The team a project is given to: any team, or none, for an owner or admin; a team the caller maintains otherwise."""
    if caller.project_id or caller.app_id:
        raise HTTPException(
            403, "a token limited to a project or app cannot manage projects"
        )

    team = directory.team(org.id, team_id) if team_id else None

    if team_id and team is None:
        raise HTTPException(404, "team not found")

    if caller.is_admin(org.id):
        allowed(caller, org, "project.manage")

        return team.id if team else None

    if team is None:
        raise HTTPException(422, "pick the team that owns the project")

    if not can(caller.teams.get(team.id), "project.manage"):
        raise HTTPException(403, "only a maintainer of the team can give it a project")

    ok, why = caller.allows(None, "project.manage")

    if not ok:
        raise HTTPException(403, why)

    return team.id


@router.post("/projects", status_code=201)
def create_project(
    body: schemas.CreateProjectRequest,
    caller: CallerDep,
    directory: ProjectsRepoDep,
    x_organization: OrganizationHeader = None,
) -> common.Created:
    org = required_org(caller, x_organization, None)
    team_id = owning_team(caller, directory, org, body.team_id)
    project = directory.create_project(
        org.id, body.name, body.description or "", team_id
    )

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
    project = project_of(
        directory, caller, org, project_id, "project.manage", narrowed=False
    )

    if not body.team_id:
        allowed(caller, org, "org.manage")
    else:
        owning_team(caller, directory, org, body.team_id)

    directory.assign_project_team(org.id, project.id, body.team_id or None)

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
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )

    if cloud:
        permitted(caller, project, "app.release")
        response.status_code = 202

        return common.Removed(
            job=JobDispatcher(queue).destroy_project(org, project, caller, repositories)
        )

    removed, deleted = projects.delete(org, project, repositories)

    return common.Removed(removed=removed, repositories=deleted)

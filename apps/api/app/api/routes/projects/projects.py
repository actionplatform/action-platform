"""Projects: listing, creation, team assignment, deletion."""

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    CallerDep,
    CiDep,
    LegacyOrganizationQuery,
    OrganizationHeader,
    OrgDep,
    ProjectContextDep,
    ProjectDirectoryDep,
    ProjectsDep,
    ProjectViewDep,
    QueueDep,
    allowed,
    brief_answer,
    permitted,
    project_of,
    requested_org,
    required_org,
)
from app.modules.governance.api import HELD, HeldChangesDep, requester, waiting
from app.schemas import common, projects as schemas
from app.schemas.briefs import BriefView
from app.schemas.common import Page, answered
from app.services.access.job_dispatcher import JobDispatcher

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/projects")
def projects(
    caller: CallerDep,
    view: ProjectViewDep,
    ci: CiDep,
    x_organization: OrganizationHeader = None,
    organization: LegacyOrganizationQuery = None,
    page: int | None = None,
    per: int = 10,
    with_ci: bool = Query(False, alias="ci"),
) -> list[schemas.ProjectRow] | Page[schemas.ProjectRow]:
    """The projects the caller sees with their apps; `ci=true` adds each app's CI kind (`none` when it has none)."""
    org = requested_org(caller, x_organization, organization)
    kinds = ci.kinds if with_ci else None

    found = (
        view.across(caller, page, per, kinds)
        if org is None
        else view.rows(caller, org, page, per, kinds)
    )

    return answered(found, page)


@router.get("/projects/{project_id}")
def project(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    view: ProjectViewDep,
) -> schemas.ProjectRow:
    return view.row(caller, org, project_of(writes, caller, org, project_id))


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
    writes: ProjectDirectoryDep,
    context: ProjectContextDep,
):
    """A self-contained Markdown brief to start work on the project: its apps with type, stack and repository, how they relate, what runs where, open vulnerabilities per app, recent activity and the git-flow rules; only the apps within the caller's reach. text/markdown, or `{markdown}` when the caller accepts JSON."""
    project = project_of(writes, caller, org, project_id)
    apps = [a for a in writes.apps_of(project.id) if caller.reaches(project, a.id)]
    markdown = context.build(project, apps)

    return brief_answer(request, markdown, BriefView)


@router.post("/projects", status_code=201)
def create_project(
    body: schemas.CreateProjectRequest,
    caller: CallerDep,
    directory: ProjectDirectoryDep,
    x_organization: OrganizationHeader = None,
) -> common.Created:
    org = required_org(caller, x_organization, None)
    team_id = directory.owning_team(caller, org.id, body.team_id)
    project = directory.create_project(
        org.id, body.name, body.description or "", team_id
    )

    return common.Created(id=project.id, name=project.name, slug=project.slug)


@router.put("/projects/{project_id}/team", responses=HELD, response_model=common.Ok)
def set_project_team(
    project_id: str,
    body: schemas.ProjectTeam,
    caller: CallerDep,
    directory: ProjectDirectoryDep,
    held: HeldChangesDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok | JSONResponse:
    """The team that owns the project. When the project's policy holds team membership changes, nothing changes yet: 202 with `approval` and `message`, and it happens once approved."""
    org = required_org(caller, x_organization, None)
    project = project_of(
        directory, caller, org, project_id, "project.manage", narrowed=False
    )

    if not body.team_id:
        allowed(caller, org, "org.manage")
    else:
        directory.owning_team(caller, org.id, body.team_id)

    row = held.project_team(org.id, project.id, body.team_id or None, requester(caller))

    if row is not None:
        return waiting(row.id)

    directory.assign_project_team(org.id, project.id, body.team_id or None)

    return common.Ok()


@router.post(
    "/projects/team", include_in_schema=False, responses=HELD, response_model=common.Ok
)
def assign_project_team(
    body: schemas.ProjectTeamRequest,
    caller: CallerDep,
    directory: ProjectDirectoryDep,
    held: HeldChangesDep,
    x_organization: OrganizationHeader = None,
) -> common.Ok | JSONResponse:
    return set_project_team(
        body.project_id,
        schemas.ProjectTeam(team_id=body.team_id),
        caller,
        directory,
        held,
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
    writes: ProjectDirectoryDep,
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


@router.get("/repositories/known")
def repository_known(
    repository: str,
    caller: CallerDep,
    projects: ProjectsDep,
) -> schemas.RepositoryKnown:
    """Whether `repository` (owner/name or a git URL) is an app in any organization the caller belongs to, whatever the token reaches; the CLI refuses to run a deploy, rollback or release of such a checkout on its machine. Nothing else about the app is said, and an organization the caller is not in is never searched."""
    return schemas.RepositoryKnown(
        known=projects.knows_repository(
            [org.id for org, _ in caller.organizations], repository
        )
    )

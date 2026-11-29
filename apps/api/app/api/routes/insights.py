"""The organization's dashboard, an app's activity and a release's timeline."""

from fastapi import APIRouter, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectsRepoDep,
    app_of,
    project_of,
)
from app.schemas import insights as schemas
from app.services.insights import InsightsService

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/dashboard")
def dashboard(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
    writes: ProjectsRepoDep,
    fresh: bool = False,
    tz: str | None = None,
) -> schemas.Dashboard:
    """The organization's day over the projects the caller sees."""
    seen = (
        None
        if caller.is_admin(org.id)
        else [p.id for p in writes.projects_of(org.id) if caller.reaches(p)]
    )
    data = InsightsService(db).dashboard(
        org.id, caller.project_id, caller.app_id, fresh=fresh, tz=tz, project_ids=seen
    )

    return schemas.Dashboard(**data)


@router.get("/projects/{project_id}/apps/{app_id}/activity")
def app_activity(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
    kind: str | None = None,
    limit: int = 50,
) -> schemas.AppActivity:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    events = InsightsService(db).app_activity(org.id, project.id, app.id, kind, limit)

    return schemas.AppActivity(events=[schemas.Event(**e) for e in events])


@router.get("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/timeline")
def timeline(
    project_id: str,
    app_id: str,
    tag: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.Timeline:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    found = InsightsService(db).timeline(app.id, tag)

    return schemas.Timeline(
        release=schemas.ReleaseRow.model_validate(
            found["release"], from_attributes=True
        ),
        previous=schemas.ReleaseRow.model_validate(
            found["previous"], from_attributes=True
        )
        if found["previous"]
        else None,
        pull_requests=[
            schemas.PullRequestRow.model_validate(p, from_attributes=True)
            for p in found["pull_requests"]
        ],
        ci_runs=[
            schemas.CiRunRow.model_validate(c, from_attributes=True)
            for c in found["ci_runs"]
        ],
        deployments=[
            schemas.DeploymentRow.model_validate(d, from_attributes=True)
            for d in found["deployments"]
        ],
    )

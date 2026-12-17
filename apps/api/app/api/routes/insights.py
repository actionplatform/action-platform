"""The organization's dashboard, an app's activity and a release's timeline."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from action_platform.core.access import can
from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.modules.agents import SessionsService
from app.schemas import insights as schemas
from app.schemas.common import utc
from app.services.insights import InsightsService, Management, audience_of

router = APIRouter(prefix="/api/v1", tags=["management"])

SESSION_KIND = "session"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _seen_projects(
    org: OrgDep, caller: CallerDep, writes: ProjectDirectoryDep
) -> list[str] | None:
    if caller.is_admin(org.id):
        return None

    return [p.id for p in writes.projects_of(org.id) if caller.reaches(p)]


@router.get("/dashboard")
def dashboard(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
    writes: ProjectDirectoryDep,
    fresh: bool = False,
    tz: str | None = None,
) -> schemas.Dashboard:
    """The organization's day over the projects the caller sees."""
    seen = _seen_projects(org, caller, writes)
    data = InsightsService(db).dashboard(
        org.id, caller.project_id, caller.app_id, fresh=fresh, tz=tz, project_ids=seen
    )

    return schemas.Dashboard(**data)


@router.get("/dashboard/in-progress")
def dashboard_in_progress(
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
    writes: ProjectDirectoryDep,
) -> list[schemas.ActiveDeployment]:
    """Only the deployments still queued, running or waiting, uncached."""
    rows = InsightsService(db).in_progress(
        org.id,
        caller.project_id,
        caller.app_id,
        _seen_projects(org, caller, writes),
    )

    return [schemas.ActiveDeployment(**row) for row in rows]


@router.get("/insights")
def insights(
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
    writes: ProjectDirectoryDep,
    scope: str = "org",
    id: str | None = None,
    period: int = 30,
    section: str = "overview",
    page: int = 1,
    per_page: int = 25,
) -> schemas.Insights:
    """Overview, delivery or risk over the projects the caller sees — the organization's, or one project's with `scope=project&id=` — for the last `period` days against the `period` before; the section's table is paginated."""
    if scope == "project":
        if not id:
            raise HTTPException(400, "scope=project needs id")

        projects = [project_of(writes, caller, org, id)]
    else:
        projects = [p for p in writes.projects_of(org.id) if caller.reaches(p)]

    audience = audience_of(
        projects,
        caller.project_role,
        caller.is_admin(org.id) and not caller.project_id and not caller.app_id,
        caller.app_id,
    )
    data = Management(db).section(
        org.id,
        audience,
        scope,
        period,
        section,
        page,
        per_page,
        projects[0].id if scope == "project" else None,
    )

    return schemas.Insights(**data)


@router.get("/projects/{project_id}/apps/{app_id}/activity")
def app_activity(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    kind: str | None = None,
    limit: int = 50,
) -> schemas.AppActivity:
    """The app's latest events, newest first; `kind=session` keeps only the agent sessions and their events, which every other listing also carries."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    size = max(1, min(int(limit), 100))
    names = {
        "app_id": app.id,
        "app": app.name,
        "project_id": project.id,
        "project": project.name,
    }
    sessions_service = SessionsService(db)
    lens = sessions_service.lens(
        project.id, caller.user.id, can(caller.project_role(project), "project.manage")
    )
    sessions = [{**names, **e} for e in sessions_service.activity(app.id, size, lens)]

    if kind == SESSION_KIND:
        return schemas.AppActivity(events=[schemas.Event(**e) for e in sessions])

    events = InsightsService(db).app_activity(org.id, project.id, app.id, kind, size)

    if kind is None:
        events = sorted(
            [*events, *sessions],
            key=lambda e: utc(e["at"]) if e.get("at") else EPOCH,
            reverse=True,
        )[:size]

    return schemas.AppActivity(events=[schemas.Event(**e) for e in events])


@router.get("/projects/{project_id}/apps/{app_id}/releases/{tag:path}/timeline")
def timeline(
    project_id: str,
    app_id: str,
    tag: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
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

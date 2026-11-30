"""Adoption of a project's apps: where each one stands, and the job that opens their install pull requests."""

from fastapi import APIRouter, Query, Request

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    app_of,
    project_of,
)
from app.api.dependencies.briefs import brief_answer
from app.schemas import projects as schemas
from app.schemas.briefs import BriefView
from app.services.projects.adoption import (
    Adoption,
    AdoptionPrompt,
    latest_plan,
    plan_of,
)

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/projects/{project_id}/adoption")
def adoption(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
) -> list[schemas.AdoptionRow]:
    project = project_of(writes, caller, org, project_id)
    service = Adoption(writes, queue)
    apps = service.apps_of(project, [], lambda a: caller.reaches(project, a.id))

    return [schemas.AdoptionRow.model_validate(row) for row in service.states(apps)]


@router.post("/projects/{project_id}/install", status_code=202)
def install(
    project_id: str,
    body: schemas.ProjectInstallRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
) -> schemas.InstallQueued:
    """A dry run (the default) answers each app's plan; `dry_run: false` commits on `chore/<code>` and opens a pull request per repository. Both run on the worker. An app that already has platform.toml reads as `installed`, unless a type, language or ci the request names (per app, or for the run) differs from its [project] table: then it reads as `update` with the changes, and the pull request updates those keys."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    service = Adoption(writes, queue)
    apps = service.apps_of(
        project, body.app_ids(), lambda a: caller.reaches(project, a.id)
    )
    request = body.model_dump(exclude={"apps"}) | {
        "overrides": body.overrides(),
        "chosen": body.chosen(),
    }
    job = service.enqueue(org, project, apps, caller.user.id, request)

    return schemas.InstallQueued(job=job.id, poll=f"/api/v1/jobs/{job.id}")


@router.get("/projects/{project_id}/install/plan")
def install_plan(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    db: DbDep,
    job: str | None = Query(None, max_length=255),
) -> schemas.ProjectInstallPlan:
    """The plan of a finished install dry run of the project: the one named by `job`, else the newest; each app the caller reaches with its state and the files it would create and keep. Needs `project.manage`, like the install."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    found, result = latest_plan(db, org, project, job)
    reached = {
        a.id
        for a in Adoption(writes, queue).apps_of(
            project, [], lambda a: caller.reaches(project, a.id)
        )
    }

    return schemas.ProjectInstallPlan(
        job=found.id,
        finished_at=found.finished_at,
        branch=result.get("branch"),
        apps=[
            schemas.ProjectInstallPlanApp.model_validate(row)
            for row in result.get("apps") or []
            if row.get("app_id") in reached
        ],
    )


@router.get(
    "/projects/{project_id}/adoption/{app_id}/prompt",
    response_model=BriefView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def adoption_prompt(
    project_id: str,
    app_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    job: str | None = Query(None, max_length=255),
):
    """A self-contained Markdown brief a coding agent follows to review one app's install plan and install it locally: text/markdown, or `{markdown}` when the caller accepts JSON. The plan is the app's entry in the finished install dry run named by `job`, else the newest one; needs `project.manage`, like the install."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app = app_of(writes, caller, project, app_id)
    result = plan_of(db, org, project, app, job)
    markdown = AdoptionPrompt(db).build(project, app, result)

    return brief_answer(request, markdown, BriefView)

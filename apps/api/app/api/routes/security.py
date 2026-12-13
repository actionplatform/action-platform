"""Security of a project: known vulnerabilities across its apps, the per-app matrix, the weekly trend, scanning now, the platform's fix pull request and accepting a risk."""

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectDirectoryDep,
    QueueDep,
    brief_answer,
    project_of,
)
from app.schemas import security as schemas
from app.services.security import (
    FixPrompt,
    SecurityView,
    queue_fix,
    queue_scans,
    risk_view,
)

router = APIRouter(prefix="/api/v1", tags=["management"])


def _scope(
    writes: ProjectDirectoryDep,
    org: OrgDep,
    caller: CallerDep,
    project_id: str,
    permission: str | None = None,
):
    project = project_of(writes, caller, org, project_id, permission)
    apps = [
        a for a in writes.active_apps_of(project.id) if caller.reaches(project, a.id)
    ]

    return project, apps


@router.get("/projects/{project_id}/security")
def project_security(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    filter: schemas.Filter = "all",
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
) -> schemas.ProjectSecurity:
    """Open vulnerabilities grouped by id: running in production first, then those with a fix, then by severity and age."""
    project, apps = _scope(writes, org, caller, project_id)

    return schemas.ProjectSecurity(
        **SecurityView(db).overview(project, apps, filter, page, per_page)
    )


@router.get("/projects/{project_id}/security/apps")
def project_security_apps(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.AppSecurityList:
    _, apps = _scope(writes, org, caller, project_id)

    return schemas.AppSecurityList(**SecurityView(db).apps(apps))


@router.get("/projects/{project_id}/security/trend")
def project_security_trend(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    weeks: int = Query(5, ge=1, le=52),
) -> schemas.SecurityTrend:
    _, apps = _scope(writes, org, caller, project_id)

    return schemas.SecurityTrend(**SecurityView(db).trend(apps, weeks))


@router.get(
    "/projects/{project_id}/security/prompt",
    response_model=schemas.FixPromptView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def project_security_prompt(
    project_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    filter: schemas.Filter = "all",
    vuln: str | None = Query(None, max_length=255),
    app: str | None = Query(None, max_length=255),
):
    """A self-contained Markdown brief a coding agent follows to fix the vulnerabilities of the view: text/markdown, or `{markdown}` when the caller accepts JSON."""
    project, apps = _scope(writes, org, caller, project_id)
    markdown = FixPrompt(db).build(project, apps, filter, vuln, app)

    return brief_answer(request, markdown, schemas.FixPromptView)


@router.get("/projects/{project_id}/security/scan")
def project_security_scan(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.SecurityScanState:
    """Whether a scan of the project is queued or running, and when the last one finished."""
    _, apps = _scope(writes, org, caller, project_id)

    return schemas.SecurityScanState(**SecurityView(db).scan_state(apps))


@router.post("/projects/{project_id}/security/scan", status_code=202)
def scan_project_security(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
) -> schemas.SecurityScanQueued:
    """A `security_scan` job per app at user priority; an app already waiting joins its queued scan."""
    _, apps = _scope(writes, org, caller, project_id, "app.sync")

    return schemas.SecurityScanQueued(
        jobs=queue_scans(queue, org.id, apps, user_id=caller.user.id)
    )


@router.post("/projects/{project_id}/security/fix-pr", status_code=202)
def open_security_fix_pr(
    project_id: str,
    body: schemas.SecurityFixRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    queue: QueueDep,
) -> schemas.SecurityFixQueued:
    """The platform's fix pull request for one app: the open one when there is one, otherwise a `security_fix` job that bumps the vulnerable dependencies of its default branch on the app's code host — follow it with the job's logs."""
    _, apps = _scope(writes, org, caller, project_id, "app.flow")
    app = next((a for a in apps if a.id == body.app_id), None)

    if app is None:
        raise HTTPException(404, "app not found")

    pr = SecurityView(db).platform_fix_pr(app.id)

    if pr is not None:
        return schemas.SecurityFixQueued(
            pull_request=schemas.FixPullRequest(number=pr.number, url=pr.url)
        )

    return schemas.SecurityFixQueued(
        job_id=queue_fix(queue, org.id, app, user_id=caller.user.id)
    )


@router.post("/projects/{project_id}/security/risks", status_code=201)
def accept_risk(
    project_id: str,
    body: schemas.AcceptRiskRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
) -> schemas.AcceptedRisk:
    """Accept a vulnerability for one app or, without `app_id`, every app of the project, until a date."""
    project, apps = _scope(writes, org, caller, project_id, "project.manage")
    row = SecurityView(db).accept(
        project,
        apps,
        body.vuln_id,
        body.app_id,
        body.reason,
        body.until,
        caller.user.name or caller.user.email,
        caller.user.id,
    )
    db.commit()

    return schemas.AcceptedRisk(**risk_view(row))


@router.delete("/projects/{project_id}/security/risks/{vuln_id}", status_code=204)
def revoke_risk(
    project_id: str,
    vuln_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    app_id: str | None = None,
) -> Response:
    project, _ = _scope(writes, org, caller, project_id, "project.manage")
    SecurityView(db).revoke(project, vuln_id, app_id)
    db.commit()

    return Response(status_code=204)

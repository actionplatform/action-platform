"""Security of a project: known vulnerabilities across its apps, the per-app matrix, the weekly trend, scanning now and accepting a risk."""

from fastapi import APIRouter, Query, Request, Response

from app.api.dependencies import (
    CallerDep,
    DbDep,
    OrgDep,
    ProjectsRepoDep,
    QueueDep,
    allowed,
    project_of,
)
from app.schemas import security as schemas
from app.services.security import FixPrompt, SecurityView, queue_scans, risk_view

router = APIRouter(prefix="/api/v1", tags=["management"])


def _scope(writes: ProjectsRepoDep, org: OrgDep, caller: CallerDep, project_id: str):
    project = project_of(writes, org, project_id)
    apps = [
        a for a in writes.apps_of(project.id) if caller.within_reach(a.id, project.id)
    ]

    return project, apps


@router.get("/projects/{project_id}/security")
def project_security(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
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
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.AppSecurityList:
    _, apps = _scope(writes, org, caller, project_id)

    return schemas.AppSecurityList(**SecurityView(db).apps(apps))


@router.get("/projects/{project_id}/security/trend")
def project_security_trend(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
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
    writes: ProjectsRepoDep,
    db: DbDep,
    filter: schemas.Filter = "all",
    vuln: str | None = Query(None, max_length=255),
    app: str | None = Query(None, max_length=255),
):
    """A self-contained Markdown brief a coding agent follows to fix the vulnerabilities of the view: text/markdown, or `{markdown}` when the caller accepts JSON."""
    project, apps = _scope(writes, org, caller, project_id)
    markdown = FixPrompt(db).build(project, apps, filter, vuln, app)

    if "application/json" in request.headers.get("accept", ""):
        return schemas.FixPromptView(markdown=markdown)

    return Response(markdown, media_type="text/markdown; charset=utf-8")


@router.post("/projects/{project_id}/security/scan", status_code=202)
def scan_project_security(
    project_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    queue: QueueDep,
) -> schemas.SecurityScanQueued:
    """A `security_scan` job per app at user priority; an app already waiting joins its queued scan."""
    allowed(caller, org, "app.sync", whole_org=False)
    _, apps = _scope(writes, org, caller, project_id)

    return schemas.SecurityScanQueued(
        jobs=queue_scans(queue, org.id, apps, user_id=caller.user.id)
    )


@router.post("/projects/{project_id}/security/risks", status_code=201)
def accept_risk(
    project_id: str,
    body: schemas.AcceptRiskRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectsRepoDep,
    db: DbDep,
) -> schemas.AcceptedRisk:
    """Accept a vulnerability for one app or, without `app_id`, every app of the project, until a date."""
    allowed(caller, org, "project.manage", whole_org=False)
    project, apps = _scope(writes, org, caller, project_id)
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
    writes: ProjectsRepoDep,
    db: DbDep,
    app_id: str | None = None,
) -> Response:
    allowed(caller, org, "project.manage", whole_org=False)
    project, _ = _scope(writes, org, caller, project_id)
    SecurityView(db).revoke(project, vuln_id, app_id)
    db.commit()

    return Response(status_code=204)

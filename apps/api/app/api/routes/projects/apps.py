"""Apps inside a project: added from a repository or generated, their host, their imported activity."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.dependencies import (
    CallerDep,
    CiDep,
    DbDep,
    ImportPagesDep,
    IntegrationsDep,
    OrganizationHeader,
    OrgDep,
    ProjectDirectoryDep,
    ProjectsDep,
    ProtectionDep,
    QueueDep,
    app_of,
    brief_answer,
    permitted,
    project_of,
    requested_org,
)
from app.api.dependencies.services import get_app_context
from app.schemas import common, projects as schemas
from app.schemas.briefs import BriefView
from app.services.access.job_dispatcher import JobDispatcher
from app.services.app_brief import ContextPrompt
from app.services.projects.move import AppMover
from app.services.protection import queue_apply
from app.services.service_access.defaults import RepoDefaults
from app.services.workspace.app_context import AppContext

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/projects/{project_id}/apps", status_code=201)
def add_app(
    project_id: str,
    body: schemas.AddAppToProject,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
    protection: ProtectionDep,
    queue: QueueDep,
    db: DbDep,
    request: Request,
) -> schemas.AppAdded:
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app, entry = projects.add_app(org, project, body.url, body.install)
    db.commit()

    if protection.enforced(org.id, app):
        queue_apply(queue, org.id, app.id, app.registry_id)

    RepoDefaults(request.app.state.db, request.app.state.sealer, org.id).apply(body.url)

    return schemas.AppAdded(
        id=app.id,
        registry_id=app.registry_id,
        name=app.name,
        installed=entry.get("installed"),
        report=entry.get("report"),
    )


@router.post("/projects/{project_id}/apps/init", status_code=201)
def init_app(
    project_id: str,
    body: schemas.InitAppInProject,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
) -> schemas.AppInitialized:
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app, result = projects.init_app(
        org, project, body, body.source_host_id, body.template_source
    )

    return schemas.AppInitialized(
        id=app.id,
        registry_id=app.registry_id,
        name=app.name,
        pushed=bool(result.get("pushed")),
    )


@router.delete(
    "/projects/{project_id}/apps/{app_id}",
    response_model=common.Removed,
    responses={202: {"model": common.Removed}},
)
def delete_app(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
    queue: QueueDep,
    response: Response,
    repository: bool = False,
    cloud: bool = False,
) -> common.Removed:
    """`cloud` tears the deploy stacks down first, on the worker; the app leaves the platform when that job is done (202 with the job id)."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app = writes.app(project.id, app_id)

    if app is None:
        return common.Removed()

    if cloud:
        permitted(caller, project, "app.release")
        response.status_code = 202

        return common.Removed(
            job=JobDispatcher(queue).destroy_app(org, app, caller, repository)
        )

    removed, repositories = projects.delete_app(org, project, app, repository)

    return common.Removed(removed=removed, repositories=repositories)


@router.put("/projects/{project_id}/apps/{app_id}/archived")
def archive_app(
    project_id: str,
    app_id: str,
    body: schemas.Archived,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
) -> schemas.AppInProject:
    """Archive one app, or reactivate it. Archived, it leaves insights, delivery, risk and readiness totals, security counts and scans, scheduled jobs and CI-driven actions; its history stays."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app = writes.app(project.id, app_id)

    if app is None:
        raise HTTPException(404, "app not found")

    projects.archive_app(app, body.archived)

    return schemas.AppInProject(
        id=app.id,
        name=app.name,
        registry_id=app.registry_id,
        source_host_id=app.source_host_id,
        last_synced_at=app.last_synced_at,
        archived_at=app.archived_at,
    )


@router.get("/projects/{project_id}/apps/{app_id}/removal")
def app_removal(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
) -> schemas.AppRemoval:
    """What removing the app loses: its scopes, deployments, readiness checks, scans, jobs, CI link, code host, protection and adoption state. `manifest` false (with a warning) when the repository has no platform.toml, so the app could not be added again before the platform is installed on it; null when it could not be read."""
    project = project_of(
        writes, caller, org, project_id, "project.manage", narrowed=False
    )
    app = app_of(writes, caller, project, app_id)

    return schemas.AppRemoval(**projects.removal(org, app))


def _moved(
    caller, writes, queue, refs: list[str], project: str, dry_run: bool, header
) -> schemas.AppsMoved:
    mover = AppMover(writes, queue)
    wanted = requested_org(caller, header, None) if header else None
    org, target, moves = mover.plan(caller, refs, project, wanted)

    if not dry_run:
        mover.apply(org, caller, moves)

    def ref(p) -> schemas.ProjectRef:
        return schemas.ProjectRef(id=p.id, name=p.name, slug=p.slug)

    return schemas.AppsMoved(
        dry_run=dry_run,
        project=ref(target),
        apps=[
            schemas.AppMove(
                id=m.app.id,
                registry_id=m.app.registry_id,
                name=m.app.name,
                from_project=ref(m.source),
                to_project=ref(m.target),
                moved=m.moves,
            )
            for m in moves
        ],
    )


@router.post("/apps/move")
def move_apps(
    body: schemas.MoveAppsRequest,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    x_organization: OrganizationHeader = None,
) -> schemas.AppsMoved:
    """Move several apps (ids or registry ids) into `project` (id or slug) of the same organization at once; every app is checked before any moves. Only the project changes: ids, scopes, deployments, releases, readiness, jobs, scans, CI link, code host, protection, adoption and pending edits stay. Needs project.manage on each source project and on the target; `dry_run` answers what would move."""
    return _moved(
        caller, writes, queue, body.apps, body.project, body.dry_run, x_organization
    )


@router.post("/apps/{app_id}/move")
def move_app(
    app_id: str,
    body: schemas.MoveAppRequest,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    queue: QueueDep,
    x_organization: OrganizationHeader = None,
) -> schemas.AppsMoved:
    """Move the app (id or registry id) into `project` (id or slug) of the same organization. Only the project changes: its id, scopes, deployments, releases, readiness, jobs, scans, CI link, code host, protection, adoption and pending edits stay; nothing is cloned and platform.toml is not checked. Needs project.manage on both projects; recorded in the app's jobs and activity. `dry_run` answers what would move."""
    return _moved(
        caller, writes, queue, [app_id], body.project, body.dry_run, x_organization
    )


@router.put("/projects/{project_id}/apps/{app_id}/host")
def set_app_host(
    project_id: str,
    app_id: str,
    body: schemas.AppHostRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    integrations: IntegrationsDep,
) -> schemas.AppHostRequest:
    project = project_of(writes, caller, org, project_id, "project.manage")
    app = app_of(writes, caller, project, app_id)

    if body.source_host_id and integrations.host(org.id, body.source_host_id) is None:
        raise HTTPException(404, "host not found")

    writes.set_app_host(app, body.source_host_id or None)

    return schemas.AppHostRequest(source_host_id=app.source_host_id)


@router.get("/projects/{project_id}/apps/{app_id}/releases")
def releases(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pages: ImportPagesDep,
    page: int = 1,
    per: int = 10,
) -> schemas.ReleasePage:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return pages.releases_page(app.id, page, per)


@router.get("/projects/{project_id}/apps/{app_id}/pull-requests")
def pull_requests(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    pages: ImportPagesDep,
    page: int = 1,
    per: int = 10,
    head: str | None = None,
) -> schemas.PullRequestPage:
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)

    return pages.pull_requests_page(app.id, page, per, head)


@router.post("/projects/{project_id}/apps/{app_id}/imports", status_code=201)
def sync_imports(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    projects: ProjectsDep,
    pages: ImportPagesDep,
) -> schemas.Imports:
    project = project_of(writes, caller, org, project_id, "app.sync")
    app = app_of(writes, caller, project, app_id)
    errors = projects.sync_activity(org, app)

    return pages.imports(app.id, errors)


@router.get(
    "/projects/{project_id}/apps/{app_id}/context-prompt",
    response_model=BriefView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def app_context_prompt(
    project_id: str,
    app_id: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    db: DbDep,
    ci: CiDep,
    context: AppContext = Depends(get_app_context),
):
    """A self-contained Markdown brief that readies any coding agent to work on the app: repository and branches, stack, scopes and what runs in each, CI, git-flow rules, open vulnerabilities, recent releases and deployments, where to start. text/markdown, or `{markdown}` when the caller accepts JSON."""
    project = project_of(writes, caller, org, project_id)
    app = app_of(writes, caller, project, app_id)
    config = context.config_of(app)
    markdown = ContextPrompt(db).build(
        project,
        app,
        (context.configs.get(app.registry_id) or {}).get("project") or {},
        list(config.targets),
        ci.link(org.id, app),
    )

    return brief_answer(request, markdown, BriefView)

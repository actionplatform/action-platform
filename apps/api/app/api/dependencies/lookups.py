"""Rows a route needs to find or shape before answering."""

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.access import ROLE_LABELS
from app.core.db.models import Organization, PullRequest, Release
from app.repositories.projects import ProjectsRepository
from app.repositories.releases import ReadinessStore
from app.repositories.scopes import ScopeStore
from app.schemas import integrations as hosts, organization, projects
from app.schemas.common import page_bounds
from app.services.access.caller import Caller


def team_role(team_id: str, name: str, role: str) -> organization.TeamRole:
    return organization.TeamRole(
        id=team_id, name=name, role=role, role_label=ROLE_LABELS.get(role, role)
    )


def org_dict(organization: Organization) -> dict:
    return {"id": organization.id, "name": organization.name, "slug": organization.slug}


def host_row(host) -> hosts.HostRow:
    return hosts.HostRow(
        id=host.id,
        kind=host.kind,
        name=host.name,
        base_url=host.base_url,
        username=host.username,
        default_owner=host.default_owner,
        auth_kind=host.auth_kind,
        login=host.login,
        created_at=host.created_at,
    )


def releases_page(
    db: DbSession, app_id: str, page: int, per: int
) -> projects.ReleasePage:
    page, per, offset = page_bounds(page, per)
    rows = db.scalars(
        select(Release)
        .where(Release.app_id == app_id)
        .order_by(Release.published_at.desc().nullslast(), Release.synced_at.desc())
        .offset(offset)
        .limit(per)
    ).all()
    total = db.scalar(
        select(func.count()).select_from(Release).where(Release.app_id == app_id)
    )

    scopes = {row.name for row in ScopeStore(db).for_app(app_id)}
    readiness = {
        release_id: {stage: v for stage, v in verdicts.items() if stage in scopes}
        for release_id, verdicts in ReadinessStore(db)
        .summary([r.id for r in rows])
        .items()
    }

    return projects.ReleasePage(
        items=[
            projects.ReleaseRow.model_validate(
                {
                    **{
                        k: getattr(r, k)
                        for k in projects.ReleaseRow.model_fields
                        if k != "readiness"
                    },
                    "readiness": readiness.get(r.id, {}),
                }
            )
            for r in rows
        ],
        total=int(total or 0),
        page=page,
        per=per,
    )


def pull_requests_page(
    db: DbSession, app_id: str, page: int, per: int
) -> projects.PullRequestPage:
    page, per, offset = page_bounds(page, per)
    rows = db.scalars(
        select(PullRequest)
        .where(PullRequest.app_id == app_id)
        .order_by(PullRequest.updated_at.desc())
        .offset(offset)
        .limit(per)
    ).all()
    total = db.scalar(
        select(func.count())
        .select_from(PullRequest)
        .where(PullRequest.app_id == app_id)
    )

    return projects.PullRequestPage(
        items=[
            projects.PullRequestRow.model_validate(p, from_attributes=True)
            for p in rows
        ],
        total=int(total or 0),
        page=page,
        per=per,
    )


def imports_of(
    db: DbSession, app_id: str, errors: dict | None = None
) -> projects.Imports:
    releases = db.scalars(
        select(Release)
        .where(Release.app_id == app_id)
        .order_by(Release.published_at.desc())
    ).all()
    pulls = db.scalars(
        select(PullRequest)
        .where(PullRequest.app_id == app_id)
        .order_by(PullRequest.updated_at.desc())
    ).all()

    return projects.Imports(
        releases=[
            projects.ReleaseRow.model_validate(r, from_attributes=True)
            for r in releases
        ],
        pull_requests=[
            projects.PullRequestRow.model_validate(p, from_attributes=True)
            for p in pulls
        ],
        errors=errors or {},
    )


def project_of(
    writes: ProjectsRepository,
    caller: Caller,
    org: Organization,
    project_id: str,
    permission: str | None = None,
    narrowed: bool = True,
):
    """The project, when it exists for the caller (404 otherwise, so a name never leaks), and when their role on it and the token allow `permission` (403); `narrowed=False` also refuses a token limited to one project or app."""
    project = writes.project(org.id, project_id)

    if project is None or not caller.reaches(project):
        raise HTTPException(404, "project not found")

    ok, why = caller.may(project, permission)

    if not ok:
        raise HTTPException(403, why)

    if not narrowed and (caller.project_id or caller.app_id):
        raise HTTPException(
            403, "a token limited to a project or app cannot manage the project"
        )

    return project


def app_of(writes: ProjectsRepository, caller: Caller, project, app_id: str):
    app = writes.app(project.id, app_id)

    if app is None or not caller.reaches(project, app.id):
        raise HTTPException(404, "app not found")

    return app

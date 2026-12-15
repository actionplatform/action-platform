"""Branches of an app and of the organization: what each one stands for on the code host, and pruning the ones a merged pull request left behind."""

from typing import Any

from fastapi import APIRouter

from action_platform.core.exception import ActionPlatformError
from app.api.dependencies import (
    BranchesDep,
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    app_of,
    project_of,
)
from app.schemas import branches as schemas

router = APIRouter(prefix="/api/v1", tags=["management"])

BASE = "/projects/{project_id}/apps/{app_id}"


@router.get(BASE + "/branch-status")
def branch_status(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: BranchesDep,
) -> list[schemas.BranchStatus]:
    """Every remote branch of the app with its last commit date, the state of its pull request (open, merged, closed or none), whether the tip is that pull request's head and the commits ahead of the default branch."""
    app = app_of(writes, caller, project_of(writes, caller, org, project_id), app_id)

    return [schemas.BranchStatus(**row) for row in service.states(org, app)]


@router.post(BASE + "/branches/prune")
def prune_app_branches(
    project_id: str,
    app_id: str,
    body: schemas.PruneRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: BranchesDep,
) -> schemas.Prune:
    """The branches whose pull request is merged and whose tip is that pull request's head (or only platform bump commits): never the default, a protected or an open-pull-request branch. A dry run (the default) lists each with why; `dry_run: false` deletes them and audits it in the app's jobs. `include_closed` adds closed unmerged ones whose tip is the pull request head, `older_than_days` limiting them by age; closed ones are listed first. Needs app.flow."""
    project = project_of(writes, caller, org, project_id, "app.flow")
    app = app_of(writes, caller, project, app_id)
    found = service.prune(
        org,
        app,
        caller,
        body.dry_run,
        body.include_closed,
        body.older_than_days,
    )

    return schemas.Prune(
        dry_run=body.dry_run,
        total=len(found["deleted"] if not body.dry_run else found["branches"]),
        apps=[schemas.AppPrune(**found)],
    )


@router.post("/branches/prune")
def prune_organization_branches(
    body: schemas.PruneRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: BranchesDep,
) -> schemas.Prune:
    """`POST .../branches/prune` over every app of the organization the caller may flow on (app.flow); an app whose host cannot be read answers its `error` and the others go on."""
    apps: list[tuple[Any, Any]] = []

    for project in writes.projects_of(org.id):
        if not caller.reaches(project) or not caller.may(project, "app.flow")[0]:
            continue

        apps.extend(
            (project, app)
            for app in writes.active_apps_of(project.id)
            if caller.reaches(project, app.id)
        )

    answers = []

    for _, app in apps:
        try:
            answers.append(
                service.prune(
                    org,
                    app,
                    caller,
                    body.dry_run,
                    body.include_closed,
                    body.older_than_days,
                )
            )
        except ActionPlatformError as e:
            answers.append(
                {
                    "app_id": app.id,
                    "app": app.name,
                    "branches": [],
                    "deleted": [],
                    "failed": {},
                    "error": str(e),
                }
            )

    key = "branches" if body.dry_run else "deleted"

    return schemas.Prune(
        dry_run=body.dry_run,
        total=sum(len(a[key]) for a in answers),
        apps=[schemas.AppPrune(**a) for a in answers],
    )

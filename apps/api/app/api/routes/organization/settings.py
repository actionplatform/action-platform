"""Organization settings."""

from fastapi import APIRouter, Response

from app.api.dependencies import (
    CallerDep,
    OrganizationDirectoryDep,
    OrganizationRemovalDep,
    OrgDep,
    QueueDep,
    allowed,
)
from app.core.errors import NotFound
from app.modules.governance import TimezoneSetting
from app.schemas import back_merge, common, organization as schemas
from app.services.access.job_dispatcher import JobDispatcher
from app.services.organization.naming import OrganizationNaming

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.patch("/organization")
def rename_organization(
    body: schemas.OrganizationUpdate,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> schemas.OrganizationInfo:
    allowed(caller, org, "settings.manage")
    renamed = OrganizationNaming(writes).apply(org, body.name, body.slug)

    return schemas.OrganizationInfo(id=renamed.id, name=renamed.name, slug=renamed.slug)


@router.get("/settings/git-author")
def git_author(
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> schemas.GitAuthor:
    name, email = writes.git_author_of(org.id)

    return schemas.GitAuthor(name=name, email=email)


@router.put("/settings/git-author")
def set_git_author(
    body: schemas.GitAuthor,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> schemas.GitAuthor:
    allowed(caller, org, "settings.manage")
    name, email = writes.set_git_author(org.id, body.name, body.email)

    return schemas.GitAuthor(name=name, email=email)


@router.get("/settings/back-merge")
def back_merge_mode(
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> back_merge.BackMergeSetting:
    return back_merge.BackMergeSetting(mode=writes.back_merge_of(org.id))


@router.put("/settings/back-merge")
def set_back_merge_mode(
    body: back_merge.BackMergeSetting,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> back_merge.BackMergeSetting:
    """`auto`: after the stable branch moves, the platform opens the sync pull request into develop and merges it once its gates pass. `manual`: it only opens the pull request and flags it pending."""
    allowed(caller, org, "settings.manage")

    return back_merge.BackMergeSetting(mode=writes.set_back_merge(org.id, body.mode))


@router.get("/settings/timezone")
def timezone(
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> TimezoneSetting:
    return TimezoneSetting(timezone=writes.timezone_of(org.id))


@router.put("/settings/timezone")
def set_timezone(
    body: TimezoneSetting,
    org: OrgDep,
    caller: CallerDep,
    writes: OrganizationDirectoryDep,
) -> TimezoneSetting:
    """The IANA zone freeze windows and the calendar are read in (`UTC` until set). Changing it keeps every freeze at its wall-clock hours."""
    allowed(caller, org, "settings.manage")

    return TimezoneSetting(timezone=writes.change_timezone(org.id, body.timezone))


@router.delete(
    "/organizations/{organization_id}",
    status_code=204,
    response_model=None,
    responses={202: {"model": common.Removed}},
)
def delete_organization(
    organization_id: str,
    response: Response,
    org: OrgDep,
    caller: CallerDep,
    removal: OrganizationRemovalDep,
    queue: QueueDep,
    confirm: str | None = None,
    repositories: bool = False,
    cloud: bool = False,
) -> Response | common.Removed:
    """The organization leaves the platform with everything it owned. `confirm` must be its slug; only an owner may. `cloud` tears every app's deploy stacks down first, on the worker (202 with the job id)."""
    allowed(caller, org, "settings.manage")
    target = caller.member_of(organization_id)

    if target is None or target.id != org.id:
        raise NotFound("no such organization")

    removal.check(org, caller.user.id, confirm)

    if cloud:
        response.status_code = 202

        return common.Removed(
            job=JobDispatcher(queue).destroy_organization(
                org, caller, repositories, confirm or ""
            )
        )

    removal.delete(org, caller.user.id, confirm, repositories)

    return Response(status_code=204)

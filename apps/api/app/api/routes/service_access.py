"""Access on the organization's services — GitHub, built in, and those the bundled plugins own — who, audit, sync, grant, revoke, offboard, and the read-only branch protection and repository settings checks, for the caller's organization; every route needs `org.manage`, every change is a dry run unless `apply`."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.api.dependencies import CallerDep, OrganizationDirectoryDep, OrgDep, allowed
from app.core.errors import Invalid
from app.modules.governance.api import HELD, HeldChangesDep, requester, waiting
from app.schemas import service_access as schemas
from app.schemas.common import page_bounds
from app.services.service_access import ServiceAccess

router = APIRouter(prefix="/api/v1/access", tags=["access"])


def _service(
    request: Request, org: OrgDep, caller: CallerDep, repo: OrganizationDirectoryDep
) -> ServiceAccess:
    allowed(caller, org, "org.manage")

    return ServiceAccess(
        request.app.state.db, request.app.state.sealer, repo, org.id, caller.user.id
    )


@router.get("/audit")
def audit(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
    service: str | None = None,
    page: int | None = None,
    per: int = 10,
) -> schemas.Audit | schemas.AuditPage:
    answer = _service(request, org, caller, repo).audit(service)

    if page is None:
        return answer

    page, per, offset = page_bounds(page, per)

    return schemas.AuditPage(
        **{
            **answer.model_dump(),
            "services": [
                s.model_dump() for s in answer.services[offset : offset + per]
            ],
        },
        total=len(answer.services),
        page=page,
        per=per,
    )


@router.get("/grants")
def grants(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
    person: str | None = None,
    service: str | None = None,
) -> schemas.Who:
    return _service(request, org, caller, repo).who(person, service)


@router.post("/syncs")
def run_sync(
    body: schemas.SyncRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).sync(body)


@router.post("/people/{person}/grants")
def grant_person(
    person: str,
    body: schemas.PersonGrant,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).grant(
        schemas.GrantRequest(person=person, **body.model_dump())
    )


@router.delete("/people/{person}/grants/{service}/{resource:path}")
def revoke_person(
    person: str,
    service: str,
    resource: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
    apply: bool = False,
) -> schemas.Plan:
    return _service(request, org, caller, repo).revoke(
        schemas.RevokeRequest(
            person=person, service=service, resource=resource, apply=apply
        )
    )


@router.delete("/people/{person}")
def offboard_person(
    person: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
    apply: bool = False,
    remove_from_platform: bool = False,
) -> schemas.Plan:
    return _service(request, org, caller, repo).offboard(
        schemas.OffboardRequest(
            person=person, apply=apply, remove_from_platform=remove_from_platform
        )
    )


@router.get("/who", include_in_schema=False)
def who(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
    person: str | None = None,
    service: str | None = None,
) -> schemas.Who:
    return _service(request, org, caller, repo).who(person, service)


@router.post("/sync", include_in_schema=False)
def sync(
    body: schemas.SyncRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).sync(body)


@router.post("/grant", include_in_schema=False)
def grant(
    body: schemas.GrantRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).grant(body)


@router.post("/revoke", include_in_schema=False)
def revoke(
    body: schemas.RevokeRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).revoke(body)


@router.post("/offboard", include_in_schema=False)
def offboard(
    body: schemas.OffboardRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    repo: OrganizationDirectoryDep,
) -> schemas.Plan:
    return _service(request, org, caller, repo).offboard(body)


@router.get("/branch-protection")
def branch_protection(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    repo: str | None = None,
    host: str | None = None,
) -> schemas.BranchProtection:
    return _service(request, org, caller, directory).branch_protection(repo, host)


@router.get("/repo-settings")
def repo_settings(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    repo: str | None = None,
    host: str | None = None,
) -> schemas.OrgSettings:
    return _service(request, org, caller, directory).repo_settings(repo, host)


@router.put("/repo-settings", responses=HELD, response_model=schemas.RepoSettingsPlan)
def set_repo_settings(
    body: schemas.RepoSettingsRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    held: HeldChangesDep,
) -> schemas.RepoSettingsPlan | JSONResponse:
    """Turn repository settings on or off across the organization's repositories: a dry run showing each repository's value now and after, until `apply` is true. Applying is held for an approval (202) when the organization's policy holds repository settings changes. A repository whose rules refuse a setting is reported in `errors`. Needs org.manage."""
    service = _service(request, org, caller, directory)
    change = schemas.RepoSettingsChange(
        **body.model_dump(include=set(schemas.RepoSettingsChange.model_fields))
    )

    if not change.fields():
        raise Invalid("name at least one setting to change")

    plan = service.plan_repo_settings(change, body.repo, body.host)

    if not body.apply or not plan.repos:
        return plan

    row = held.repo_settings(org.id, plan, change, requester(caller))

    if row is not None:
        return waiting(row.id)

    return service.set_repo_settings(change, body.repo, body.host)


@router.get("/repo-settings/default")
def repo_settings_default(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
) -> schemas.RepoSettingsChange:
    """The repository settings written on a repository when its app joins the platform; a setting not named is left as the host has it. Needs org.manage."""
    return _service(request, org, caller, directory).repo_default()


@router.put("/repo-settings/default")
def set_repo_settings_default(
    body: schemas.RepoSettingsChange,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
) -> schemas.RepoSettingsChange:
    """Replace the default: a setting left out stops being written. It changes nothing on the repositories that exist (that is `PUT access/repo-settings`); it is written on a repository when its app is added or imported, and recorded in the audit trail. Needs org.manage."""
    return _service(request, org, caller, directory).set_repo_default(body)


@router.get("/github/branch-protection", deprecated=True)
def github_branch_protection(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    repo: str | None = None,
) -> schemas.BranchProtection:
    return _service(request, org, caller, directory).github_branch_protection(repo)


@router.get("/github/repo-settings", deprecated=True)
def github_repo_settings(
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    repo: str | None = None,
) -> schemas.OrgSettings:
    return _service(request, org, caller, directory).github_repo_settings(repo)

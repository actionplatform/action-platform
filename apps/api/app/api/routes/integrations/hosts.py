"""Code hosts connected to the organization."""

from fastapi import APIRouter

from action_platform.core.exception import ActionPlatformError
from app.api.dependencies import (
    CallerDep,
    HostProvidersDep,
    IntegrationsDep,
    OrgDep,
    allowed,
    host_row,
)
from app.schemas import integrations as schemas
from app.schemas.common import Page, paged
from app.services.templates import TemplateRepos

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/hosts")
def hosts(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.HostRow] | Page[schemas.HostRow]:
    return paged([host_row(h) for h in writes.hosts_of(org.id)], page, per)


@router.post("/hosts", status_code=201)
def add_host(
    body: schemas.AddHostRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.HostRow:
    allowed(caller, org, "connect.manage")

    return host_row(
        writes.add_host(
            org.id,
            body.kind,
            body.name or "",
            body.token,
            body.base_url,
            body.username,
            body.default_owner,
        )
    )


@router.delete("/hosts/{host_id}", status_code=204)
def remove_host(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.remove_host(org.id, host_id)
    TemplateRepos.forget(org.id)


@router.put("/hosts/{host_id}/token", status_code=204)
def rotate_host_token(
    host_id: str,
    body: schemas.HostTokenRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.update_host_token(org.id, host_id, body.token)


@router.put("/hosts/{host_id}/owner", status_code=204)
def set_host_owner(
    host_id: str,
    body: schemas.HostOwnerRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.set_host_owner(org.id, host_id, body.owner)


@router.get("/hosts/{host_id}/access")
def host_access(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
) -> dict:
    allowed(caller, org, "org.manage")

    try:
        creds = writes.credentials_for(org.id, host_id)
    except ActionPlatformError as e:
        return {"ok": False, "error": f"{e}; reconnect the host"}

    if creds is None:
        return {"ok": False, "error": "no credentials"}

    github = writes.oauth_app(org.id, "github")

    try:
        access = providers.get(creds.kind).access(
            creds, github.slug if github else None
        )
    except ActionPlatformError as e:
        return {"ok": False, "error": str(e)}

    if creds.kind == "bitbucket" and access.ok and access.installations:
        slugs = [i.account for i in access.installations]

        if not creds.owner or creds.owner not in slugs:
            first = next(
                (i for i in access.installations if i.can_create_repos),
                access.installations[0],
            )
            writes.set_host_owner(org.id, host_id, first.account)

    return access.as_dict()

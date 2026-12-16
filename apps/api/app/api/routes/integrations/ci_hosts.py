"""CI servers connected to the organization."""

from fastapi import APIRouter

from action_platform.core.exception import ActionPlatformError
from action_platform.providers.ci import build_ci_runner, missing_runner
from app.api.dependencies import (
    CallerDep,
    CiActivityDep,
    IntegrationsDep,
    OrgDep,
    allowed,
)
from app.schemas import ci as schemas
from app.schemas.common import Page, page_bounds, paged

router = APIRouter(prefix="/api/v1", tags=["management"])


def ci_host_row(host) -> schemas.CiHostRow:
    return schemas.CiHostRow(
        id=host.id,
        kind=host.kind,
        name=host.name,
        base_url=host.base_url,
        username=host.username,
        created_at=host.created_at,
        problem=missing_runner(host.kind),
    )


@router.get("/ci-hosts")
def ci_hosts(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    page: int | None = None,
    per: int = 10,
) -> list[schemas.CiHostRow] | Page[schemas.CiHostRow]:
    return paged([ci_host_row(h) for h in writes.ci_hosts_of(org.id)], page, per)


@router.post("/ci-hosts", status_code=201)
def add_ci_host(
    body: schemas.AddCiHostRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.CiHostRow:
    allowed(caller, org, "connect.manage")

    return ci_host_row(
        writes.add_ci_host(
            org.id,
            body.kind,
            body.name or "",
            body.base_url,
            body.token,
            body.username,
        )
    )


@router.delete("/ci-hosts/{host_id}", status_code=204)
def remove_ci_host(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.remove_ci_host(org.id, host_id)


@router.post("/ci-hosts/{host_id}/test")
def test_ci_host(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> dict:
    allowed(caller, org, "connect.manage")
    creds = writes.ci_credentials_for(org.id, host_id)

    if creds is None:
        return {"ok": False, "error": "ci host not found"}

    try:
        build_ci_runner(
            creds.kind,
            base_url=creds.base_url,
            token=creds.token,
            username=creds.username,
        ).test()
    except ActionPlatformError as e:
        return {"ok": False, "error": str(e)}

    return {"ok": True, "error": None}


@router.get("/ci-hosts/activity")
def ci_activity(
    org: OrgDep,
    caller: CallerDep,
    activity: CiActivityDep,
    page: int | None = None,
    per: int = 10,
) -> schemas.CiActivity | schemas.CiActivityPage:
    answer = activity.of(org.id, lambda app, project: caller.reaches(project, app.id))

    if page is None:
        return answer

    page, per, offset = page_bounds(page, per)

    return schemas.CiActivityPage(
        hosts=answer.hosts[offset : offset + per],
        total=len(answer.hosts),
        page=page,
        per=per,
    )

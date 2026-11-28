"""Whether a plugin's connection really works for this organization: the last check, a new one on demand."""

from fastapi import APIRouter

from app.api.dependencies import CallerDep, OrgDep, allowed
from app.api.dependencies.typed import ConnectionChecksDep
from app.schemas.integrations import ConnectionResult

router = APIRouter(prefix="/api/v1/connections/deploy", tags=["plugins"])


@router.get("")
def last_checks(
    org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> list[ConnectionResult]:
    return [ConnectionResult(**row) for row in checks.all(org.id)]


@router.get("/{plugin}/check")
def last_check(
    plugin: str, org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> ConnectionResult:
    return ConnectionResult(**checks.last(org.id, plugin))


@router.post("/{plugin}/check")
def check(
    plugin: str, org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> ConnectionResult:
    """Asks the plugin's service with this organization's options and identity, within a short timeout, and keeps the answer."""
    allowed(caller, org, "org.manage")

    return ConnectionResult(**checks.run(org, plugin))

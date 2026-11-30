"""The organization's audit events, for whoever manages it."""

from fastapi import APIRouter

from app.api.dependencies import (
    CallerDep,
    OrganizationDirectoryDep,
    OrgDep,
    allowed,
)
from app.schemas import organization as schemas
from app.schemas.common import Page

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/audit-events")
def audit_events(
    org: OrgDep,
    caller: CallerDep,
    directory: OrganizationDirectoryDep,
    page: int = 1,
    per: int = 10,
) -> Page[schemas.AuditEventRow]:
    """Newest first: invitations created, accepted and cancelled, imports, members removed or leaving, teams deleted, team members added, removed or given another role, the default branch protection changed. Owners and admins only (`org.manage`), with a token not limited to a project or app."""
    allowed(caller, org, "org.manage")

    return directory.audit.page(org.id, page, per)

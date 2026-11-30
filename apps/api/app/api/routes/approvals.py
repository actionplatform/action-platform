"""Approvals: the policies that say which actions wait for an approval and who approves them.

Every member of the organization reads the organization's policy; a project's exists only for whoever reaches the project. Saving the organization's policy takes `org.manage`; saving or dropping a project's override takes `project.manage` on that project."""

from fastapi import APIRouter, Response

from app.api.dependencies import (
    ApprovalPoliciesDep,
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    allowed,
    project_of,
)
from app.schemas import approvals as schemas
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller

router = APIRouter(prefix="/api/v1", tags=["management"])


def _manages_organization(caller: Caller, org: OrganizationRef) -> bool:
    ok, _ = caller.allows(org.id, "org.manage")

    return ok and not (caller.project_id or caller.app_id)


@router.get("/approval-policies")
def approval_policies(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ApprovalPoliciesDep,
    project: str | None = None,
) -> schemas.ApprovalPolicies:
    """The organization's policy, or with `project` the one that applies to that project: its own override, else the organization's."""
    if project is None:
        return schemas.ApprovalPolicies(
            **service.view(org.id, None), can_edit=_manages_organization(caller, org)
        )

    ref = project_of(writes, caller, org, project)

    return schemas.ApprovalPolicies(
        **service.view(org.id, ref.id), can_edit=caller.may(ref, "project.manage")[0]
    )


@router.put("/approval-policies")
def save_approval_policies(
    body: schemas.ApprovalPoliciesChange,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ApprovalPoliciesDep,
    project: str | None = None,
) -> schemas.ApprovalPolicies:
    """Save the organization's policy (`org.manage`), or with `project` that project's override (`project.manage` there). New requests follow it; open ones keep the policy they opened with."""
    if project is None:
        allowed(caller, org, "org.manage")
        target = None
    else:
        ref = project_of(writes, caller, org, project, "project.manage")
        target = service.project(org.id, ref.id)

    service.save(
        org.id,
        target,
        body.rules.model_dump() if body.rules else None,
        [a.model_dump() for a in body.actions],
        caller.user.id,
    )

    return schemas.ApprovalPolicies(
        **service.view(org.id, target.id if target else None), can_edit=True
    )


@router.delete("/approval-policies", status_code=204)
def drop_approval_policies(
    project: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ApprovalPoliciesDep,
) -> Response:
    """Drop a project's override (`project.manage` there): the project follows the organization's policy again."""
    ref = project_of(writes, caller, org, project, "project.manage")
    service.drop(org.id, ref.id)

    return Response(status_code=204)


@router.get("/approval-policies/preview")
def preview_approval_policies(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: ApprovalPoliciesDep,
    project: str | None = None,
) -> schemas.ApprovalPreview:
    """Who each action resolves to today, per project the caller reaches (only `project` when given), with the warnings: no approver selected, a role nobody holds, more approvals needed than people, a project with no team escalating to the organization's owners and admins."""
    if project is not None:
        ref = project_of(writes, caller, org, project)
        projects = [service.project(org.id, ref.id)]
    else:
        projects = [p for p in service.projects(org.id) if caller.reaches(p)]

    return schemas.ApprovalPreview(
        items=[
            schemas.ProjectPreview.model_validate(service.preview(org.id, p))
            for p in projects
        ]
    )

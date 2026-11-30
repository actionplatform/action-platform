"""Approvals: the requests waiting for a decision, and the policies that say which actions wait for an approval and who approves them.

A request is listed and read by whoever may decide it and whoever made it, on a project they reach (a change to a team is on no project: any token not limited to a project or app reaches it); anyone else gets 404. Deciding takes being one of the approvers the policy resolved to when the request opened — not its requester while another approver exists — and a token that may write (a team membership change: one with the admin scope). Every member of the organization reads the organization's policy; a project's exists only for whoever reaches the project. Saving the organization's policy takes `org.manage`; saving or dropping a project's override takes `project.manage` on that project."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response

from action_platform.core.access import scope_allows
from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    allowed,
    project_of,
)
from app.core.shared import people
from app.modules.governance.api.dependencies import (
    ApprovalPoliciesDep,
    ApprovalRequestsDep,
)
from app.modules.governance.schemas import approvals as schemas
from app.modules.governance.services.approvals import (
    HISTORY,
    PENDING,
    STATUSES,
    ApprovalRequests,
)
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory

router = APIRouter(prefix="/api/v1", tags=["management"])
DECIDE_SCOPES = {"team_membership": ("team.manage",)}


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
    """The organization's policy, or with `project` the one that applies to that project: its own override merged with the organization's (the stricter value of each field wins), else the organization's."""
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
    """Save the organization's policy (`org.manage`), or with `project` that project's override (`project.manage` there), which can only harden the organization's: 422 naming each field that would relax it. New requests follow it; open ones keep the policy they opened with."""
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


def _reached(
    writes: ProjectDirectory, caller: Caller, org: OrganizationRef
) -> list[str]:
    return [p.id for p in writes.projects_of(org.id) if caller.reaches(p)]


def _narrowed(caller: Caller) -> bool:
    """A token limited to one project or app, which reaches no request on a team."""
    return bool(caller.project_id or caller.app_id)


def _reached_request(
    requests: ApprovalRequests,
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    request_id: str,
):
    """The request, when it is on a project (and app, for a token limited to one) the caller reaches; 404 otherwise."""
    row = requests.get(request_id)

    reached = (
        not _narrowed(caller)
        if row.project_id is None
        else row.project_id in _reached(writes, caller, org)
    )

    if (
        row.organization_id != org.id
        or not reached
        or (caller.app_id and row.app_id != caller.app_id)
    ):
        raise HTTPException(404, "approval request not found")

    return row


def _visible(
    requests: ApprovalRequests,
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    request_id: str,
):
    """The request, when it exists for the caller: one they may decide or made, on a project they reach."""
    row = _reached_request(requests, writes, caller, org, request_id)

    if (
        row.requested_by != caller.user.id
        and caller.user.id not in requests.approver_ids(row)
    ):
        raise HTTPException(404, "approval request not found")

    return row


@router.get("/approvals")
def list_approvals(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    requests: ApprovalRequestsDep,
    status: Literal[
        "pending", "history", "approved", "rejected", "expired", "cancelled"
    ]
    | None = None,
    project: str | None = None,
    kind: str | None = None,
) -> schemas.ApprovalList:
    """The requests the caller may decide or made, newest first: `status` pending, history (approved, rejected, expired, cancelled) or one status; `counts` are over every status with the same filters, `to_decide` the pending ones still waiting for the caller."""
    projects = _reached(writes, caller, org)

    if project is not None:
        projects = [p for p in projects if p == project]

    rows = [
        r
        for r in requests.listed(
            org.id,
            caller.user.id,
            None,
            projects,
            kind,
            unbound=project is None and not _narrowed(caller),
        )
        if not (caller.app_id and r.app_id != caller.app_id)
    ]
    views = requests.views(rows, caller.user.id)
    wanted = {
        None: STATUSES,
        "pending": (PENDING,),
        "history": HISTORY,
    }.get(status, (status,))

    return schemas.ApprovalList(
        items=[
            schemas.ApprovalRequestView.model_validate(v)
            for v in views
            if v["status"] in wanted
        ],
        counts=schemas.ApprovalCounts(
            pending=sum(1 for v in views if v["status"] == PENDING),
            history=sum(1 for v in views if v["status"] in HISTORY),
            to_decide=sum(1 for v in views if v["can_decide"]),
        ),
    )


@router.get("/approvals/counts")
def approval_counts(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    requests: ApprovalRequestsDep,
) -> schemas.ApprovalCounts:
    """The counts of `GET /approvals` without the requests: pending, history and `to_decide` (pending ones waiting for the caller's decision), for a badge. A pending request past its time counts in the history before the sweep settles it."""
    found = requests.counts(
        org.id,
        caller.user.id,
        _reached(writes, caller, org),
        unbound=not _narrowed(caller),
        app_id=caller.app_id,
    )

    return schemas.ApprovalCounts(**found)


@router.get("/approvals/{request_id}")
def get_approval(
    request_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    requests: ApprovalRequestsDep,
) -> schemas.ApprovalRequestView:
    row = _visible(requests, writes, caller, org, request_id)

    return schemas.ApprovalRequestView.model_validate(
        requests.view(row, caller.user.id)
    )


def _decide(
    decision: str,
    request_id: str,
    body: schemas.ApprovalDecisionRequest | None,
    org: OrganizationRef,
    caller: Caller,
    writes: ProjectDirectory,
    requests: ApprovalRequests,
) -> schemas.ApprovalRequestView:
    row = _reached_request(requests, writes, caller, org, request_id)
    needs = DECIDE_SCOPES.get(row.kind, ("app.flow", "app.release"))

    if caller.scope is not None and not any(
        scope_allows(caller.scope, p) for p in needs
    ):
        raise HTTPException(
            403, f"the token's scope ({' '.join(caller.scope)}) cannot decide a request"
        )

    row = requests.decide(
        request_id,
        caller.user.id,
        people.label(caller.user),
        decision,
        body.note if body else None,
        caller.client or ("token" if caller.token_id else "web"),
    )

    return schemas.ApprovalRequestView.model_validate(
        requests.view(row, caller.user.id)
    )


@router.post("/approvals/{request_id}/approve")
def approve(
    request_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    requests: ApprovalRequestsDep,
    body: schemas.ApprovalDecisionRequest | None = None,
) -> schemas.ApprovalRequestView:
    """Approve, with an optional note. 403 when the caller is not one of its approvers, or is its requester while another approver exists; 409 when it is no longer pending (an expired one, or one cancelled because the release, the branch or the readiness changed, says so). The last approval it needs runs exactly what was shown."""
    return _decide("approved", request_id, body, org, caller, writes, requests)


@router.post("/approvals/{request_id}/reject")
def reject(
    request_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    requests: ApprovalRequestsDep,
    body: schemas.ApprovalDecisionRequest | None = None,
) -> schemas.ApprovalRequestView:
    """Reject, with an optional note: nothing runs, and the deploy stops."""
    return _decide("rejected", request_id, body, org, caller, writes, requests)

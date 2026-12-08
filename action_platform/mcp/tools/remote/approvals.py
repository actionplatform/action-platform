"""Approval requests: what waits for a decision and the decision itself."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, org_of, project_of
from action_platform.remote.client import Remote

RequestId = Annotated[
    str,
    Field(description="An approval request id, from deployments_approvals or a deploy"),
]


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("deployments", "approvals"),
        aliases=("list_approvals",),
        annotations=READ_ONLY,
    )
    def list_approvals(
        status: Annotated[
            Literal[
                "pending", "history", "approved", "rejected", "expired", "cancelled"
            ]
            | None,
            Field(
                description="pending, history (approved, rejected, expired, cancelled) or one status; default every one"
            ),
        ] = "pending",
        project: Annotated[
            str | None,
            Field(
                description="project id or slug from projects_list; only its requests"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Approvals:
        """The approval requests the caller may decide or made: a deploy, rollback, release, merge to the default branch, team membership change or app settings change the policy holds until the people it resolves to (team roles or members of the team owning the project, or of the team a change is about; the organization's owners and admins for a project with no team) approve it. Each says who may decide, how many approvals it needs, when it expires, and what its approvers were shown (`snapshot`: release, readiness and dry run of a deploy; branch, commit and next version of a release; number and head of a pull request; `before` and `after` of a change). `can_decide` and `why_not` answer for the caller; `counts.to_decide` is what waits for them."""
        project_id = None

        if project is not None:
            row = project_of(remote, project, organization)
            project_id, organization = row.id, org_of(row)

        return remote.approvals(status, project_id, organization)

    @tool(
        mcp,
        operation("deployments", "decide"),
        aliases=("decide_approval",),
        annotations=DESTRUCTIVE,
    )
    def decide_approval(
        id: RequestId,
        decision: Annotated[
            Literal["approve", "reject"],
            Field(
                description="approve runs what the request shows once it has the approvals it needs; reject runs nothing"
            ),
        ],
        note: Annotated[
            str | None,
            Field(description="Why, kept on the request and in the app's activity"),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.ApprovalRequest:
        """Approve or reject an approval request as the caller. Only the people the policy resolved to decide; the requester (an agent session counts as the person who owns it) cannot approve their own request while another approver exists. A request whose release, branch, readiness, pull request head or changed value moved is cancelled instead, and an expired one runs nothing. Show the request (deployments_approvals) and ask the user before deciding."""
        if decision == "approve":
            return remote.approve(id, note, organization)

        return remote.reject(id, note, organization)

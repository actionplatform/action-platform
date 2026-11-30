"""Approval requests: what waits for a decision, who may decide it, and what its approvers were shown."""

from __future__ import annotations

from typing import Any

from action_platform.remote.schemas.base import Open, UtcDateTime


class ApprovalHeld(Open):
    """A call the approval policy holds: nothing ran yet; it runs once `approval` is approved (list_approvals, decide_approval)."""

    approval: str
    message: str


class ApprovalApprover(Open):
    user_id: str
    name: str
    rules: list[str]
    decision: str | None
    eligible: bool


class ApprovalDecision(Open):
    user_id: str
    name: str | None
    decision: str
    note: str | None
    via: str | None
    at: UtcDateTime


class ApprovalRequest(Open):
    """`snapshot` holds what the approvers were shown (release, readiness, the deploy's dry run, live version); `can_decide` and `why_not` answer for the caller."""

    id: str
    kind: str
    action: str
    title: str
    status: str
    project: dict[str, Any] | None
    team: dict[str, Any] | None
    app: dict[str, Any] | None
    scope: str | None
    criticality: str | None
    version: str | None
    requested_by: dict[str, Any] | None
    requested_via: str | None
    agent: bool
    created_at: UtcDateTime
    opened_at: UtcDateTime | None
    expires_at: UtcDateTime
    decided_at: UtcDateTime | None
    emailed_at: UtcDateTime | None
    reason: str | None
    required: int
    approvals: int
    escalated: bool
    approvers: list[ApprovalApprover]
    decisions: list[ApprovalDecision]
    policy: dict[str, Any]
    snapshot: dict[str, Any]
    can_decide: bool
    why_not: str | None


class ApprovalCounts(Open):
    pending: int
    history: int
    to_decide: int


class Approvals(Open):
    items: list[ApprovalRequest]
    counts: ApprovalCounts

"""Approval policies and approval requests."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime

ApprovalAction = Literal[
    "deploy_critical",
    "deploy_high_medium",
    "deploy_test_low",
    "rollback",
    "release",
    "merge",
    "team_membership",
    "app_settings",
    "repo_settings",
]
ApprovalKind = Literal[
    "deploy",
    "rollback",
    "release",
    "merge",
    "team_membership",
    "app_settings",
    "repo_settings",
]
ApproverRole = Literal["maintainer", "deployer", "developer"]
PolicySource = Literal["project", "organization", "default"]


class ApprovalRules(BaseModel):
    email_approvers: bool = True
    no_self_approval: bool = True


class PolicyAction(BaseModel):
    """One action of a policy. `enforced` is false for an action the platform does not hold for an approval yet."""

    action: ApprovalAction
    kind: ApprovalKind
    label: str
    hint: str
    enforced: bool
    enabled: bool
    required: int
    roles: list[ApproverRole]
    member_ids: list[str]
    expires_hours: int | None
    default_expires_hours: int


class FloorAction(BaseModel):
    action: ApprovalAction
    enabled: bool
    required: int
    roles: list[ApproverRole]
    member_ids: list[str]
    expires_hours: int | None


class PolicyFloor(BaseModel):
    """The organization's policy a project's override can only harden."""

    rules: ApprovalRules
    actions: list[FloorAction]


class ApprovalPolicies(BaseModel):
    """The policy that applies to the organization (`project_id` null) or to one project: the organization's, the defaults when nothing is saved, or (`source` project) the project's own merged with the organization's, the stricter value of each field winning. For a project, `organization` is the policy it can only harden and `ineffective` names the fields of its saved override that would relax it, which do not apply."""

    project_id: str | None
    source: PolicySource
    overridden: bool
    rules: ApprovalRules
    actions: list[PolicyAction]
    updated_at: UtcDateTime | None
    updated_by: str | None
    can_edit: bool
    organization: PolicyFloor | None = None
    ineffective: list[str] = []


class PolicyActionChange(BaseModel):
    action: ApprovalAction
    enabled: bool = False
    required: int = Field(default=1, ge=1, le=3)
    roles: list[ApproverRole] = []
    member_ids: list[str] = []
    expires_hours: int | None = Field(default=None, ge=1, le=720)


class ApprovalPoliciesChange(BaseModel):
    """What a save sends: the rules and any actions; an action left out keeps what applies now."""

    rules: ApprovalRules | None = None
    actions: list[PolicyActionChange] = []


class ResolvedApprover(BaseModel):
    user_id: str
    name: str
    rules: list[str]


class PreviewWarning(BaseModel):
    code: Literal[
        "no_approver",
        "empty_role",
        "not_in_team",
        "required_exceeds",
        "escalated",
        "no_people",
        "outside_organization",
    ]
    message: str
    role: str | None = None


class ActionPreview(BaseModel):
    action: ApprovalAction
    enabled: bool
    required: int
    approvers: list[ResolvedApprover]
    count: int
    escalated: bool
    sole_approver: bool
    text: str
    warnings: list[PreviewWarning]


class PreviewPerson(BaseModel):
    user_id: str
    name: str
    role: str


class PreviewTeam(BaseModel):
    id: str
    name: str
    members: list[PreviewPerson]


class ProjectPreview(BaseModel):
    """Who each action resolves to on one project today. `team.members` and `escalation` let a page recompute an unsaved policy the same way."""

    project_id: str
    project_name: str
    source: PolicySource
    team: PreviewTeam | None
    escalation: list[PreviewPerson]
    actions: list[ActionPreview]


class ApprovalPreview(BaseModel):
    items: list[ProjectPreview]


ApprovalStatus = Literal["pending", "approved", "rejected", "expired", "cancelled"]


class Named(BaseModel):
    id: str
    name: str


class RequestPerson(BaseModel):
    user_id: str
    name: str


class RequestApprover(BaseModel):
    """One person the policy resolved to when the request opened: the rules that made them an approver, their decision, and whether they may decide (the requester may not while another approver exists)."""

    user_id: str
    name: str
    rules: list[str]
    decision: Literal["approved", "rejected"] | None
    eligible: bool


class RequestDecision(BaseModel):
    user_id: str
    name: str | None
    decision: Literal["approved", "rejected"]
    note: str | None
    via: str | None
    at: UtcDateTime


class RequestEvent(BaseModel):
    """One event of a request: `approval.requested`, `approval.decided`, `approval.expiring`, `approval.cancelled` or `approval.executed`, the `status` it left the request in and, once an approved request ran, its `outcome` (`ok` or `failed`), `job` and `detail`."""

    kind: str
    at: UtcDateTime
    status: str | None = None
    outcome: Literal["ok", "failed"] | None = None
    job: str | None = None
    detail: str | None = None


class ApprovalRequestView(BaseModel):
    """A request and what its approvers were shown. `snapshot` holds the release (`tag`, `sha`), `newest_release`, the branch `head`, `readiness` (`verdict`, `failing`, `checks`), `live_version`, the deploy's `dry_run` and its `deployments`, and the `reason` a hotfix deployed during a freeze names; for a release the `branch`, its `sha`, the `current` and `next` versions and the release's `dry_run`; for a merge the pull request's `number`, `url`, `head`, `base`, its `sha`, `method`, `problems` and the merge's `dry_run`; once an approved request ran, its `outcome` (`ok`, `job`, and the result or `error`) and `executed` (`ok`, `job`). `events` is the request's timeline, on the request itself only (None in lists). `job_id` is the job that last ran for it; `policy` the policy it opened with. `requested_via` names the program of an agent session (`agent` true), `web`, or `platform` for a deploy the platform queued itself."""

    id: str
    kind: ApprovalKind
    action: ApprovalAction
    title: str
    status: ApprovalStatus
    project: Named | None
    team: Named | None
    app: Named | None
    scope: str | None
    criticality: str | None
    version: str | None
    job_id: str | None = None
    requested_by: RequestPerson | None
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
    approvers: list[RequestApprover]
    decisions: list[RequestDecision]
    policy: dict[str, Any]
    snapshot: dict[str, Any]
    can_decide: bool
    why_not: str | None
    events: list[RequestEvent] | None = None


class ApprovalHeld(BaseModel):
    """A call the approval policy holds: nothing ran; it runs once `approval` is approved."""

    approval: str
    message: str


class ApprovalCounts(BaseModel):
    pending: int
    history: int
    to_decide: int


class ApprovalList(BaseModel):
    items: list[ApprovalRequestView]
    counts: ApprovalCounts


class ApprovalDecisionRequest(BaseModel):
    note: str | None = Field(default=None, max_length=2000)

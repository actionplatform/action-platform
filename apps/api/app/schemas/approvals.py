"""Approval policies and approval requests."""

from typing import Literal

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
]
ApprovalKind = Literal[
    "deploy", "rollback", "release", "merge", "team_membership", "app_settings"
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


class ApprovalPolicies(BaseModel):
    """The policy that applies to the organization (`project_id` null) or to one project: its own (`source` project), the organization's, or the defaults when nothing is saved."""

    project_id: str | None
    source: PolicySource
    overridden: bool
    rules: ApprovalRules
    actions: list[PolicyAction]
    updated_at: UtcDateTime | None
    updated_by: str | None
    can_edit: bool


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

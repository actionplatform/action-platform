"""Approvals: the policy that says which actions wait for whom, and the requests waiting for a decision."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.governance.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class ApprovalPolicySet(Base):
    """The rules of an organization's policy (`project_id` None) or of one project's override."""

    __tablename__ = "approval_policy_set"
    __table_args__ = (
        Index("ix_approval_policy_set_org", "organization_id", "project_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE")
    )
    email_approvers: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    no_self_approval: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    updated_by: Mapped[str | None] = mapped_column(KEY)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class ApprovalPolicy(Base):
    """One action of a policy set: `roles` and `member_ids` are JSON lists; `expires_hours` None means the action's default."""

    __tablename__ = "approval_policy"
    __table_args__ = (UniqueConstraint("set_id", "action"), {"schema": SCHEMA})

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    set_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.approval_policy_set.id", ondelete="CASCADE"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(SHORT, nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    required: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    roles: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    member_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    expires_hours: Mapped[int | None] = mapped_column(Integer)


class ApprovalRequest(Base):
    """An action waiting for a decision, on a project (none for a change to a team): what runs (`body`), what the approvers were shown (`snapshot`), the policy and the approvers it resolved to when it opened (`policy`, `approvers`), all JSON."""

    __tablename__ = "approval_request"
    __table_args__ = (
        Index("ix_approval_request_org_status", "organization_id", "status"),
        Index("ix_approval_request_job", "job_id"),
        Index("ix_approval_request_status_expires", "status", "expires_at"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE")
    )
    app_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    action: Mapped[str] = mapped_column(SHORT, nullable=False)
    scope: Mapped[str | None] = mapped_column(SHORT)
    criticality: Mapped[str | None] = mapped_column(SHORT)
    version: Mapped[str | None] = mapped_column(SHORT)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="pending", server_default="pending"
    )
    requested_by: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("user.id", ondelete="SET NULL")
    )
    requested_via: Mapped[str | None] = mapped_column(SHORT)
    agent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    job_id: Mapped[str | None] = mapped_column(KEY)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    policy: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    approvers: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    required: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    reason: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    opened_at: Mapped[datetime | None] = mapped_column(DateTime)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime)
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime)


class ApprovalDecision(Base):
    __tablename__ = "approval_decision"
    __table_args__ = (UniqueConstraint("request_id", "user_id"), {"schema": SCHEMA})

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    request_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.approval_request.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(KEY, nullable=False)
    name: Mapped[str | None] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(SHORT, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    via: Mapped[str | None] = mapped_column(SHORT)
    at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class ApprovalEvent(Base):
    """`approval.requested`, `approval.decided`, `approval.expiring`, `approval.cancelled` or `approval.executed`, with its JSON payload."""

    __tablename__ = "approval_event"
    __table_args__ = (
        Index("ix_approval_event_org_at", "organization_id", "at"),
        Index("ix_approval_event_request", "request_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    request_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.approval_request.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

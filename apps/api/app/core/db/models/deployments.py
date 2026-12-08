"""Deployments: a release arriving at one of the app's targets, whoever executed it."""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.base import KEY, SHORT, Base, now
from app.core.db.models.projects import App

DEPLOYMENT_STATUSES = (
    "queued",
    "running",
    "success",
    "failure",
    "verified",
    "unverified",
    "paused",
    "awaiting_approval",
    "rolling_back",
    "rolled_back",
    "aborted",
)
SHIPPED_STATUSES = ("success", "verified", "unverified")
STEP_STATUSES = (
    "pending",
    "running",
    "waiting",
    "succeeded",
    "failed",
    "skipped",
    "cancelled",
)


class Deployment(Base):
    __tablename__ = "deployment"
    __table_args__ = (
        UniqueConstraint("app_id", "target", "executor", "external_ref"),
        Index("ix_deployment_app_started", "app_id", "started_at"),
        Index("ix_deployment_release", "release_id"),
        Index("ix_deployment_job", "job_id"),
        Index("ix_deployment_status_app", "status", "app_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    target: Mapped[str] = mapped_column(SHORT, nullable=False)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    stage: Mapped[str | None] = mapped_column(SHORT)
    version: Mapped[str] = mapped_column(SHORT, nullable=False)
    release_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("release.id", ondelete="SET NULL")
    )
    sha: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(SHORT, nullable=False)
    executor: Mapped[str] = mapped_column(SHORT, nullable=False)
    external_ref: Mapped[str] = mapped_column(SHORT, nullable=False)
    job_id: Mapped[str | None] = mapped_column(KEY)
    ci_run_id: Mapped[str | None] = mapped_column(KEY)
    url: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    synced_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    strategy: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="recreate", server_default="recreate"
    )
    strategy_config: Mapped[str | None] = mapped_column(Text)
    safety: Mapped[str | None] = mapped_column(Text)
    operations: Mapped[str | None] = mapped_column(Text)
    force_reason: Mapped[str | None] = mapped_column(Text)
    skipped_gates: Mapped[str | None] = mapped_column(Text)
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class DeploymentStep(Base):
    """One step of a deployment's plan, stored when the deployment starts and advanced by the `deploy_step` job."""

    __tablename__ = "deployment_step"
    __table_args__ = (
        UniqueConstraint("deployment_id", "position"),
        Index("ix_deployment_step_deployment", "deployment_id", "position"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    deployment_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("deployment.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    params: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )
    status: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="pending", server_default="pending"
    )
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    job_id: Mapped[str | None] = mapped_column(KEY)
    not_before: Mapped[datetime | None] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    result: Mapped[str | None] = mapped_column(Text)


class DeploymentEvent(Base):
    """What happened to a deployment and who did it: a step that failed, an approval, a pause, an abort."""

    __tablename__ = "deployment_event"
    __table_args__ = (
        Index("ix_deployment_event_app_at", "app_id", "at"),
        Index("ix_deployment_event_deployment", "deployment_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    deployment_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("deployment.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)
    actor: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class AwsLegacyPrefix(Base):
    """A scope whose AWS resources were made under `ap-<org>-<project>-<app>`: its deploys keep that prefix, so nothing is made again under another name."""

    __tablename__ = "aws_legacy_prefix"

    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), primary_key=True
    )
    stage: Mapped[str] = mapped_column(SHORT, primary_key=True)
    prefix: Mapped[str] = mapped_column(SHORT, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

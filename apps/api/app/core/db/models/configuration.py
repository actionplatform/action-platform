"""What platform.toml holds, kept by the platform — one row per registered app; the file in the repository is a mirror written on request."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.models.base import KEY, SHORT, Base, now


class AppConfig(Base):
    __tablename__ = "app_config"

    registry_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    data: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    held: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, onupdate=now
    )


class AppSnapshot(Base):
    __tablename__ = "app_snapshot"

    registry_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    data: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    taken_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, onupdate=now
    )


class ChangeRun(Base):
    """One application of an app's pending changes to its repository: the issue, branch, commit and pull request it opened, and in automatic mode the CI wait, the merge, the release and the deploy after it."""

    __tablename__ = "change_run"
    __table_args__ = (
        Index("ix_change_run_app_created", "app_id", "created_at"),
        Index("uq_change_run_active", "active_key", unique=True),
        Index("ix_change_run_waiting", "status", "next_check_at"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(KEY, nullable=False)
    user_id: Mapped[str | None] = mapped_column(KEY)
    mode: Mapped[str] = mapped_column(SHORT, nullable=False)
    status: Mapped[str] = mapped_column(SHORT, nullable=False, default="queued")
    active_key: Mapped[str | None] = mapped_column(SHORT)
    overlay: Mapped[str | None] = mapped_column(SHORT)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reason: Mapped[str | None] = mapped_column(Text)
    base: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    branch: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    head_sha: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    merge_sha: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    issue_number: Mapped[int | None] = mapped_column(Integer)
    issue_url: Mapped[str | None] = mapped_column(Text)
    pr_number: Mapped[int | None] = mapped_column(Integer)
    pr_url: Mapped[str | None] = mapped_column(Text)
    release: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    scope: Mapped[str | None] = mapped_column(SHORT)
    release_job_id: Mapped[str | None] = mapped_column(KEY)
    release_tag: Mapped[str | None] = mapped_column(SHORT)
    deploy_job_id: Mapped[str | None] = mapped_column(KEY)
    waiting_since: Mapped[datetime | None] = mapped_column(DateTime)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime)
    events: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

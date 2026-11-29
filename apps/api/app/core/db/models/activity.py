"""Releases — the platform's own table, one row per tag whatever source named it — their readiness per stage, pull requests imported from the code host, and each back-merge of the stable branch into develop."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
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


class Release(Base):
    __tablename__ = "release"
    __table_args__ = (
        UniqueConstraint("app_id", "tag"),
        Index("ix_release_app_published", "app_id", "published_at"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    tag: Mapped[str] = mapped_column(SHORT, nullable=False)
    component: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="", server_default=""
    )
    version: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="", server_default=""
    )
    name: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    author: Mapped[str | None] = mapped_column(Text)
    sha: Mapped[str | None] = mapped_column(Text)
    prerelease: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(SHORT, nullable=False)
    shape: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="stable", server_default="stable"
    )
    synced_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class ReleaseReadiness(Base):
    """Whether a release can reach a stage, as the worker last checked: the checks as JSON, the verdict, and the job that produced them."""

    __tablename__ = "release_readiness"
    __table_args__ = (
        UniqueConstraint("release_id", "stage", name="uq_release_readiness_stage"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    release_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("release.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(SHORT, nullable=False)
    status: Mapped[str] = mapped_column(SHORT, nullable=False, default="queued")
    ok: Mapped[bool | None] = mapped_column(Boolean)
    checks: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    job_id: Mapped[str | None] = mapped_column(KEY)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, onupdate=now, server_default=func.now()
    )
    release: Mapped[Release] = relationship(foreign_keys=[release_id])


class PullRequest(Base):
    __tablename__ = "pull_request"
    __table_args__ = (Index("ix_pull_request_app_updated", "app_id", "updated_at"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(Text)
    head: Mapped[str] = mapped_column(Text, nullable=False)
    base: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(SHORT, nullable=False)
    draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    merged_at: Mapped[datetime | None] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(SHORT, nullable=False)
    first_commit_at: Mapped[datetime | None] = mapped_column(DateTime)
    first_review_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved: Mapped[bool | None] = mapped_column(Boolean)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class BackMerge(Base):
    """One pull request that brings the stable branch back into develop: what it was opened for, where it stands, and when the platform looks at it next."""

    __tablename__ = "back_merge"
    __table_args__ = (
        Index("ix_back_merge_app_created", "app_id", "created_at"),
        Index("ix_back_merge_due", "status", "next_check_at"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(SHORT, nullable=False, default="auto")
    trigger: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    stable: Mapped[str] = mapped_column(SHORT, nullable=False)
    ref: Mapped[str] = mapped_column(SHORT, nullable=False)
    branch: Mapped[str] = mapped_column(SHORT, nullable=False)
    status: Mapped[str] = mapped_column(SHORT, nullable=False, default="waiting")
    reason: Mapped[str | None] = mapped_column(Text)
    missing: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    pr_number: Mapped[int | None] = mapped_column(Integer)
    pr_url: Mapped[str | None] = mapped_column(Text)
    head_sha: Mapped[str | None] = mapped_column(SHORT)
    merge_sha: Mapped[str | None] = mapped_column(SHORT)
    user_id: Mapped[str | None] = mapped_column(KEY)
    waiting_since: Mapped[datetime | None] = mapped_column(DateTime)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, onupdate=now, server_default=func.now()
    )

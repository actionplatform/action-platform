"""Fix with AI: each run of the agent on an app, how it ended and its transcript, kept for audit."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.models.base import KEY, SHORT, Base, now


class AiFixRun(Base):
    __tablename__ = "ai_fix_run"
    __table_args__ = (
        Index("ix_ai_fix_run_app_created", "app_id", "created_at"),
        Index("uq_ai_fix_run_active", "active_key", unique=True),
        Index("ix_ai_fix_run_waiting", "status", "next_check_at"),
    )

    job_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(KEY, nullable=False)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    mode: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="sandbox", server_default="sandbox"
    )
    target: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    active_key: Mapped[str | None] = mapped_column(SHORT)
    status: Mapped[str] = mapped_column(SHORT, nullable=False, default="queued")
    user_id: Mapped[str | None] = mapped_column(KEY)
    base: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    branch: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    isolation: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    cancel_requested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    summary: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    tests: Mapped[str | None] = mapped_column(Text)
    transcript: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    model: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    steps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    input_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    pr_number: Mapped[int | None] = mapped_column(Integer)
    pr_url: Mapped[str | None] = mapped_column(Text)
    brief: Mapped[str | None] = mapped_column(Text)
    base_sha: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    head_sha: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    issue_number: Mapped[int | None] = mapped_column(Integer)
    issue_url: Mapped[str | None] = mapped_column(Text)
    waiting_since: Mapped[datetime | None] = mapped_column(DateTime)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime)
    events: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

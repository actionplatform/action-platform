"""AI: each organization's opt-in, provider, model and sealed key, the tokens it spent per month, and every task result kept for reuse."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.base import KEY, SHORT, Base, now
from app.core.db.models.organization import Organization


class AiSettings(Base):
    __tablename__ = "ai_settings"

    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider: Mapped[str] = mapped_column(SHORT, nullable=False, default="xai")
    model: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    mode: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="ci", server_default="ci"
    )
    key_encrypted: Mapped[str | None] = mapped_column(Text)
    key_hint: Mapped[str | None] = mapped_column(SHORT)
    monthly_token_limit: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0
    )
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])


class AiUsage(Base):
    __tablename__ = "ai_usage"

    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[str] = mapped_column(SHORT, primary_key=True)
    input_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    calls: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)


class AiResult(Base):
    __tablename__ = "ai_result"
    __table_args__ = (
        Index(
            "ix_ai_result_reuse",
            "organization_id",
            "task",
            "digest",
            "prompt_version",
            "model",
        ),
        Index("ix_ai_result_job", "job_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str | None] = mapped_column(KEY)
    job_id: Mapped[str | None] = mapped_column(KEY)
    task: Mapped[str] = mapped_column(SHORT, nullable=False)
    digest: Mapped[str] = mapped_column(SHORT, nullable=False)
    prompt_version: Mapped[str] = mapped_column(SHORT, nullable=False)
    provider: Mapped[str] = mapped_column(SHORT, nullable=False)
    model: Mapped[str] = mapped_column(SHORT, nullable=False)
    output: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    dropped: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    input_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

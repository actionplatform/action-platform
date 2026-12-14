"""Agent sessions: one coding agent's run on one app, opened and closed by the person driving it."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.agents.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class AgentSession(Base):
    """`status` is `running` or `waiting` while open, `done`, `cancelled` or `failed` once closed; `actor_id` is the person whose token opened it."""

    __tablename__ = "agent_session"
    __table_args__ = (
        Index("ix_agent_session_app", "app_id", "created_at"),
        Index("ix_agent_session_organization", "organization_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    actor_id: Mapped[str | None] = mapped_column(KEY)
    actor_name: Mapped[str | None] = mapped_column(SHORT)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str | None] = mapped_column(SHORT)
    issue: Mapped[str | None] = mapped_column(SHORT)
    branch: Mapped[str | None] = mapped_column(SHORT)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)

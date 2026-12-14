"""Agent session events: what a session did on its app, newest last."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.agents.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class AgentSessionEvent(Base):
    """`kind` is one of the event kinds the service names; `title` says what happened, `detail` and `url` add to it."""

    __tablename__ = "agent_session_event"
    __table_args__ = (
        Index("ix_agent_session_event_session", "session_id", "created_at"),
        Index("ix_agent_session_event_app", "app_id", "created_at"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.agent_session.id", ondelete="CASCADE"),
        nullable=False,
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    actor_id: Mapped[str | None] = mapped_column(KEY)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str | None] = mapped_column(String(32))
    detail: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(SHORT)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

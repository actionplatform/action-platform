"""Where an app's releases are deployed: one row per scope, with its kind, its criticality and the URL its health is probed at, and the latest result of that probe."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.base import KEY, SHORT, Base, now
from app.core.db.models.projects import App


class Scope(Base):
    __tablename__ = "scope"
    __table_args__ = (UniqueConstraint("app_id", "name", name="uq_scope_app_name"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False, default="web")
    criticality: Mapped[str] = mapped_column(SHORT, nullable=False, default="low")
    health_url: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    app: Mapped[App] = relationship(foreign_keys=[app_id])


class ScopeHealth(Base):
    __tablename__ = "scope_health"

    scope_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("scope.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[str] = mapped_column(SHORT, nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

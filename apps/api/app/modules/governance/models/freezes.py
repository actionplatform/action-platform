"""Freeze windows: when production deploys are held, for which scopes and apps, organization-wide or for one project."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.governance.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class Freeze(Base):
    """`starts_at` and `ends_at` are wall-clock times in the organization's time zone; `repeat` is `none` or `weekly`; `criticalities` and `app_ids` are JSON lists, no app meaning every app."""

    __tablename__ = "freeze"
    __table_args__ = (
        Index("ix_freeze_organization", "organization_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    repeat: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="none", server_default="none"
    )
    criticalities: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    app_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

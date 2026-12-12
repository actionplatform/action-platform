"""App services: what an app enabled on the platform, one row per kind, and who provides it."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class AppService(Base):
    __tablename__ = "app_service"
    __table_args__ = (
        UniqueConstraint("app_id", "kind", name="uq_app_service_kind"),
        Index("ix_app_service_app", "app_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    provider: Mapped[str] = mapped_column(SHORT, nullable=False)
    enabled_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

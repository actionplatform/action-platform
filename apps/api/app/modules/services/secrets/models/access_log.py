"""Every write to a secret: who, which secret and scope, what they did and how it ended. Reads join it with the runtime."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class SecretAccessLog(Base):
    """`action` is `created`, `updated`, `retried` or `deleted`; `outcome` is `applied` or `failed`; `scope` is empty for an action on the whole secret."""

    __tablename__ = "secret_access_log"
    __table_args__ = (
        Index("ix_secret_access_log_app", "app_id", "created_at"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    secret_id: Mapped[str | None] = mapped_column(KEY)
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    scope: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    action: Mapped[str] = mapped_column(SHORT, nullable=False)
    outcome: Mapped[str] = mapped_column(SHORT, nullable=False)
    version: Mapped[int | None] = mapped_column(Integer)
    actor_id: Mapped[str | None] = mapped_column(KEY)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

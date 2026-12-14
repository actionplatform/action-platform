"""Platform events: what changed in an organization, in the order the stream replays it."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.events.models.schema import SCHEMA
from app.shared.db import KEY, Base, now

SERIAL = BigInteger().with_variant(Integer(), "sqlite")


class PlatformEvent(Base):
    """`id` grows with every event and is the stream's `Last-Event-ID`; `kind` is `<subject>.<change>`, `subject_id` the row that changed."""

    __tablename__ = "platform_event"
    __table_args__ = (
        Index("ix_platform_event_organization", "organization_id", "id"),
        Index("ix_platform_event_created_at", "created_at"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(SERIAL, primary_key=True, autoincrement=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE")
    )
    app_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(48), nullable=False)
    subject_id: Mapped[str] = mapped_column(KEY, nullable=False)
    status: Mapped[str | None] = mapped_column(String(32))
    title: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)

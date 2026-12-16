"""What the live stream replays: one small row per applied event, kept ten minutes."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.live.models.schema import SCHEMA
from app.shared.db import KEY, Base

SERIAL = BigInteger().with_variant(Integer(), "sqlite")


class LiveEvent(Base):
    """`id` grows with every event and is the stream's `Last-Event-ID`; `ref` the task, routine or machine key; `payload` a small JSON object, never log text. `person_id` and `machine_id` let the stream decide who sees it without reading the task."""

    __tablename__ = "live_event"
    __table_args__ = (
        Index("ix_live_event_organization", "organization_id", "id"),
        Index("ix_live_event_at", "at"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(SERIAL, primary_key=True, autoincrement=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    project_id: Mapped[str | None] = mapped_column(KEY)
    person_id: Mapped[str | None] = mapped_column(KEY)
    machine_id: Mapped[str | None] = mapped_column(String(64))
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

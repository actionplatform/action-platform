"""The machines Action Studio publishes from."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.live.models.schema import SCHEMA
from app.shared.db import KEY, Base, now


class LiveMachine(Base):
    """`machine_id` is the id Studio generated once; `last_seq` the highest event `seq` applied, which makes ingest idempotent; `online` what the sweep last announced."""

    __tablename__ = "live_machine"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "machine_id", name="uq_live_machine_organization"
        ),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    person_id: Mapped[str] = mapped_column(KEY, nullable=False)
    machine_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    os: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    studio_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now
    )
    last_seq: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"), nullable=False, default=0
    )
    running_tasks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_routines: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

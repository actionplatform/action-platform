"""Routines Studio schedules on a machine, and their runs."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.live.models.schema import SCHEMA
from app.shared.db import KEY, Base

SERIAL = BigInteger().with_variant(Integer(), "sqlite")


class LiveRoutine(Base):
    """`id` is the routine's key on the platform; `routine_id` the id Studio gave it. `app_names` and `skill_names` are JSON lists of names, never a skill's body; `person_id` is who published it."""

    __tablename__ = "live_routine"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "machine_id",
            "routine_id",
            name="uq_live_routine_machine",
        ),
        Index("ix_live_routine_project", "project_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    project_id: Mapped[str] = mapped_column(KEY, nullable=False)
    machine_id: Mapped[str] = mapped_column(String(64), nullable=False)
    routine_id: Mapped[str] = mapped_column(String(64), nullable=False)
    person_id: Mapped[str] = mapped_column(KEY, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    schedule_label: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cron: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    autonomy: Mapped[str] = mapped_column(String(16), nullable=False)
    app_names: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    skill_names: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)


class LiveRoutineRun(Base):
    """One start, end or skip of a routine; `task_ids` is a JSON list of Studio task ids."""

    __tablename__ = "live_routine_run"
    __table_args__ = (
        Index("ix_live_routine_run_routine", "routine_id", "id"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(SERIAL, primary_key=True, autoincrement=True)
    routine_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.live_routine.id", ondelete="CASCADE"),
        nullable=False,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    task_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reason: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

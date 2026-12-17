"""Tasks Studio runs, the stages they pass and the lines they print."""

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
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.live.models.schema import SCHEMA
from app.shared.db import KEY, Base

SERIAL = BigInteger().with_variant(Integer(), "sqlite")


class LiveTask(Base):
    """`id` is the task's key on the platform; `task_id` the id Studio gave it on its machine. `status` is `running`, `done`, `failed` or `cancelled`."""

    __tablename__ = "live_task"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "machine_id", "task_id", name="uq_live_task_machine"
        ),
        Index(
            "ix_live_task_project_status_started",
            "project_id",
            "status",
            desc("started_at"),
        ),
        Index("ix_live_task_organization_started", "organization_id", "started_at"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    project_id: Mapped[str] = mapped_column(KEY, nullable=False)
    app_name: Mapped[str] = mapped_column(Text, nullable=False)
    machine_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    routine_key: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    stage: Mapped[str | None] = mapped_column(String(32))
    issue_url: Mapped[str | None] = mapped_column(Text)
    pull_request_url: Mapped[str | None] = mapped_column(Text)
    person_id: Mapped[str] = mapped_column(KEY, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    summary: Mapped[str | None] = mapped_column(Text)


class LiveTaskStage(Base):
    """One change of a task's stage, in the order it arrived."""

    __tablename__ = "live_task_stage"
    __table_args__ = (
        Index("ix_live_task_stage_task", "task_id", "id"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(SERIAL, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.live_task.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class LiveTaskStep(Base):
    """A step of a task's plan, one row per `app_name` and `step_id`, rewritten by each event; `id` keeps the order of first appearance."""

    __tablename__ = "live_task_step"
    __table_args__ = (
        UniqueConstraint("task_id", "app_name", "step_id", name="uq_live_task_step"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(SERIAL, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.live_task.id", ondelete="CASCADE"), nullable=False
    )
    app_name: Mapped[str] = mapped_column(Text, nullable=False)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    tool: Mapped[str | None] = mapped_column(Text)
    effect: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    output: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class LiveLogLine(Base):
    """A line of a task's output, already masked; `line_no` counts from 1."""

    __tablename__ = "live_log_line"
    __table_args__ = ({"schema": SCHEMA},)

    task_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.live_task.id", ondelete="CASCADE"),
        primary_key=True,
    )
    line_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    step_id: Mapped[str | None] = mapped_column(String(64))

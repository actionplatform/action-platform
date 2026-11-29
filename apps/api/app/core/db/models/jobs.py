"""Queued work for the worker, and every line it wrote while doing it."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    desc,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.models.base import KEY, SHORT, Base, now


class Job(Base):
    __tablename__ = "job"
    __table_args__ = (
        UniqueConstraint("kind", "app_id", "dedupe_key", name="uq_job_dedupe"),
        Index("ix_job_app_created", "app_id", "created_at"),
        Index("ix_job_status_run_after", "status", "run_after"),
        Index("ix_job_app_kind_created", "app_id", "kind", "created_at"),
        Index("ix_job_claim_order", "status", desc("priority"), "created_at"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    status: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="queued", server_default="queued"
    )
    organization_id: Mapped[str | None] = mapped_column(KEY)
    app_id: Mapped[str | None] = mapped_column(KEY)
    dedupe_key: Mapped[str | None] = mapped_column(SHORT)
    payload: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )
    result: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    run_after: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime)
    locked_by: Mapped[str | None] = mapped_column(SHORT)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class JobLog(Base):
    """One line a job wrote, in order: the core's log records, a plugin's command output."""

    __tablename__ = "job_log"
    __table_args__ = (Index("ix_job_log_job_seq", "job_id", "seq"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    job_id: Mapped[str] = mapped_column(KEY, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    line: Mapped[str] = mapped_column(Text, nullable=False)
    at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class Worker(Base):
    """A worker process and the last time it said it was alive."""

    __tablename__ = "worker"

    name: Mapped[str] = mapped_column(SHORT, primary_key=True)
    kinds: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    host: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="", server_default=""
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    last_seen: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    sandbox: Mapped[str | None] = mapped_column(Text)

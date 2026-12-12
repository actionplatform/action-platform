"""The secrets catalog: a secret's name, version and who changed it, and its state in each scope it is applied to. The value lives only in the backend."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class ScopeState(StrEnum):
    PENDING = "pending"
    APPLIED = "applied"
    FAILED = "failed"


class Secret(Base):
    """Two secrets of an app may share a name when their scopes do not overlap; `version` grows with every write."""

    __tablename__ = "secret"
    __table_args__ = (
        Index("ix_secret_app", "app_id"),
        Index("ix_secret_organization", "organization_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[str | None] = mapped_column(KEY)
    updated_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class SecretScope(Base):
    """One scope a secret is applied to: `connection_id` is where its value was written, `version` the secret's version it holds, `error` why the last write failed."""

    __tablename__ = "secret_scope"
    __table_args__ = (
        UniqueConstraint("app_id", "name", "scope", name="uq_secret_scope_name"),
        Index("ix_secret_scope_secret", "secret_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    secret_id: Mapped[str] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.secret.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(KEY, nullable=False)
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    scope: Mapped[str] = mapped_column(SHORT, nullable=False)
    state: Mapped[str] = mapped_column(
        SHORT, nullable=False, default=ScopeState.PENDING
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    connection_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.secret_connection.id", ondelete="SET NULL")
    )
    error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

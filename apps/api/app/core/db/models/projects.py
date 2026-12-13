"""Projects, apps and the registry behind them: what the platform manages."""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.base import KEY, SHORT, TEXT_INDEX_PREFIX, Base, now
from app.core.db.models.organization import Organization


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (
        Index(
            "ix_project_org_name",
            "organization_id",
            "name",
            mysql_length={"name": TEXT_INDEX_PREFIX},
        ),
        Index("ix_project_team", "team_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(SHORT, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    team_id: Mapped[str | None] = mapped_column(KEY)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])


class App(Base):
    __tablename__ = "app"
    __table_args__ = (Index("ix_app_project", "project_id"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    project_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    registry_id: Mapped[str] = mapped_column(SHORT, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    source_host_id: Mapped[str | None] = mapped_column(KEY)
    ci_host_id: Mapped[str | None] = mapped_column(KEY)
    ci_job: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_change_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_webhook_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviews_since: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    project: Mapped[Project] = relationship(foreign_keys=[project_id])


class AppAdoption(Base):
    """Where an app stands on the way onto the platform, as the last install run found it."""

    __tablename__ = "app_adoption"

    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[str] = mapped_column(SHORT, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str | None] = mapped_column(SHORT)
    language: Mapped[str | None] = mapped_column(SHORT)
    ci: Mapped[str | None] = mapped_column(SHORT)
    change: Mapped[str | None] = mapped_column(SHORT)
    version: Mapped[str | None] = mapped_column(SHORT)
    branch: Mapped[str | None] = mapped_column(SHORT)
    pull_request_number: Mapped[int | None] = mapped_column(Integer)
    pull_request_url: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class RegistryEntry(Base):
    __tablename__ = "registry"

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    default_branch: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="", server_default=""
    )
    branch: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="", server_default=""
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class Draft(Base):
    """A file changed on an app through the API and not committed yet: the pending edit lives here, not in a clone, so any instance or worker can apply it."""

    __tablename__ = "draft"

    registry_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    path: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[str | None] = mapped_column(Text)
    base: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

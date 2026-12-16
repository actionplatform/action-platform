"""Hub items: one skill, plugin or asset an organization publishes, visible at the organization, one project or one app."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.hub.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class Visibility(StrEnum):
    ORGANIZATION = "organization"
    PROJECT = "project"
    APP = "app"
    OFFICIAL = "official"


class Kind(StrEnum):
    SKILL = "skill"
    PLUGIN = "plugin"
    ASSET = "asset"


SCOPE_COLUMNS = (
    "(scope = 'organization' AND project_id IS NULL AND app_id IS NULL)"
    " OR (scope = 'project' AND project_id IS NOT NULL AND app_id IS NULL)"
    " OR (scope = 'app' AND project_id IS NOT NULL AND app_id IS NOT NULL)"
)
OWNER = "owner_id = COALESCE(app_id, project_id, organization_id)"


class HubItem(Base):
    """`owner_id` is the id of the organization, project or app the `scope` names, so the slug is unique per owner on every dialect; `tags` is a JSON list."""

    __tablename__ = "hub_item"
    __table_args__ = (
        CheckConstraint(SCOPE_COLUMNS, name="ck_hub_item_scope"),
        CheckConstraint(OWNER, name="ck_hub_item_owner"),
        UniqueConstraint(
            "organization_id", "scope", "owner_id", "kind", "slug", name="uq_hub_item"
        ),
        Index("ix_hub_item_project", "project_id"),
        Index("ix_hub_item_app", "app_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("project.id", ondelete="CASCADE")
    )
    app_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE")
    )
    owner_id: Mapped[str] = mapped_column(KEY, nullable=False)
    scope: Mapped[str] = mapped_column(SHORT, nullable=False)
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    slug: Mapped[str] = mapped_column(SHORT, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)

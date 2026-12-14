"""Context entries: short Markdown notes people keep about one app or one project."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.context.models.schema import SCHEMA
from app.shared.db import KEY, Base, now


class ContextEntry(Base):
    """Exactly one of `project_id` and `app_id` is set: the entry is the project's or the app's; `tags` is a JSON list. `state` is `saved`, or `proposed` for a summary an agent session left that no person has saved yet; `session_id` names that session."""

    __tablename__ = "context_entry"
    __table_args__ = (
        CheckConstraint(
            "(project_id IS NULL) <> (app_id IS NULL)", name="ck_context_entry_owner"
        ),
        Index("ix_context_entry_project", "project_id"),
        Index("ix_context_entry_app", "app_id"),
        Index("ix_context_entry_organization", "organization_id"),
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
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, default="saved", server_default="saved"
    )
    session_id: Mapped[str | None] = mapped_column(KEY)
    created_by: Mapped[str | None] = mapped_column(KEY)
    updated_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

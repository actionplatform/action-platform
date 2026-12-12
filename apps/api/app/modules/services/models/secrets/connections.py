"""Secret connections: the organization's accounts in a secret backend plugin. One is the default; every secret is written through it. No value and no key is kept here."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class SecretConnection(Base):
    """`plugin` is the backend's entry-point name; `options` a JSON object of the plugin's other non-secret settings; `state` the last test's answer (`untested`, `connected`, `unauthorized`, `error`)."""

    __tablename__ = "secret_connection"
    __table_args__ = (
        Index("ix_secret_connection_organization", "organization_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    plugin: Mapped[str] = mapped_column(SHORT, nullable=False)
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    account: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    region: Mapped[str] = mapped_column(SHORT, nullable=False, default="")
    role: Mapped[str] = mapped_column(Text, nullable=False, default="")
    options: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    state: Mapped[str] = mapped_column(SHORT, nullable=False, default="untested")
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

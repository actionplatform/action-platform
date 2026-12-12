"""Runtime tokens: what an application presents to read its secrets in one scope through the platform. Only the token's SHA-256 digest and its first characters are kept."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, SHORT, Base, now


class RuntimeToken(Base):
    """Bound to one app and one scope, read-only; `prefix` names it in lists, `revoked_at` ends it for good and `expires_at`, when set, ends it then; `allowed_cidrs`, comma-separated, limits where it is read from (empty for anywhere); `issued_on_deploy` marks one the platform minted for a deploy and rotates on the next."""

    __tablename__ = "runtime_token"
    __table_args__ = (
        Index("ix_runtime_token_app", "app_id"),
        Index("ix_runtime_token_digest", "digest", unique=True),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("app.id", ondelete="CASCADE"), nullable=False
    )
    scope: Mapped[str] = mapped_column(SHORT, nullable=False)
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_address: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    allowed_cidrs: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    issued_on_deploy: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)

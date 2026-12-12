"""An organization's rules for its secrets: the longest a runtime token may live."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, Base, now


class SecretPolicy(Base):
    """`runtime_token_max_days` caps every runtime token issued in the organization; None leaves them unlimited."""

    __tablename__ = "secret_policy"
    __table_args__ = ({"schema": SCHEMA},)

    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), primary_key=True
    )
    runtime_token_max_days: Mapped[int | None] = mapped_column(Integer)
    updated_by: Mapped[str | None] = mapped_column(KEY)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

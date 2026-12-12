"""Every address a runtime token was read from, so a read from a new one stands out."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.services.models import SCHEMA
from app.shared.db import KEY, Base


class RuntimeTokenAddress(Base):
    __tablename__ = "runtime_token_address"
    __table_args__ = ({"schema": SCHEMA},)

    token_id: Mapped[str] = mapped_column(
        KEY,
        ForeignKey(f"{SCHEMA}.runtime_token.id", ondelete="CASCADE"),
        primary_key=True,
    )
    address: Mapped[str] = mapped_column(String(64), primary_key=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

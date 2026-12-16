"""Who sees a project's live activity, and how much of it."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.live.models.schema import SCHEMA
from app.shared.db import KEY, Base, now


class LiveProjectSetting(Base):
    """`audience` is `me`, `team`, `project` or `org`; `detail` is `status` or `logs`. A project without a row does not share."""

    __tablename__ = "live_project_setting"
    __table_args__ = ({"schema": SCHEMA},)

    project_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audience: Mapped[str] = mapped_column(String(16), nullable=False, default="team")
    detail: Mapped[str] = mapped_column(String(16), nullable=False, default="status")
    updated_by: Mapped[str | None] = mapped_column(KEY)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)

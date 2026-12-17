"""Who sees a project's agent sessions."""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.agents.models.schema import SCHEMA
from app.shared.db import KEY, Base, now


class AgentProjectSetting(Base):
    """`visibility` is `project`, `maintainers` or `owner`; a project without a row is `project`."""

    __tablename__ = "agent_project_setting"
    __table_args__ = ({"schema": SCHEMA},)

    project_id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(KEY, nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(16), nullable=False, default="project"
    )
    updated_by: Mapped[str | None] = mapped_column(KEY)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)

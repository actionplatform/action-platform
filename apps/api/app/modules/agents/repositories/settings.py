from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session as DbSession

from app.modules.agents.models import AgentProjectSetting


class SettingStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, project_id: str) -> AgentProjectSetting | None:
        return self.db.get(AgentProjectSetting, project_id)

    def put(
        self,
        organization_id: str,
        project_id: str,
        visibility: str,
        person_id: str,
        at: datetime,
    ) -> AgentProjectSetting:
        row = self.get(project_id)

        if row is None:
            row = AgentProjectSetting(
                project_id=project_id, organization_id=organization_id
            )
            self.db.add(row)

        row.visibility = visibility
        row.updated_by = person_id
        row.updated_at = at
        self.db.flush()

        return row

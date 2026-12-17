"""A project's agent session settings: read with the default when unset, changed with an audit event."""

from __future__ import annotations

from app.core.shared.clock import now
from app.modules.agents.repositories import SettingStore
from app.modules.agents.schemas import AgentSettings
from app.modules.agents.services.visibility import PROJECT
from app.services.organization.audit import AuditKind, AuditTrail
from app.shared.db import DbSession


class AgentSettingsService:
    def __init__(self, db: DbSession) -> None:
        self.store = SettingStore(db)
        self.audit = AuditTrail(db)

    def get(self, project_id: str) -> AgentSettings:
        row = self.store.get(project_id)

        if row is None:
            return AgentSettings(visibility=PROJECT)

        return AgentSettings.model_validate({"visibility": row.visibility})

    def put(
        self,
        organization_id: str,
        project_id: str,
        person_id: str,
        wanted: AgentSettings,
    ) -> AgentSettings:
        before = self.get(project_id)

        if before == wanted:
            return before

        self.store.put(organization_id, project_id, wanted.visibility, person_id, now())
        self.audit.record(
            organization_id,
            AuditKind.AGENT_SETTINGS_CHANGED,
            person_id,
            project_id,
            project_id=project_id,
            before=before.model_dump(),
            after=wanted.model_dump(),
        )

        return wanted

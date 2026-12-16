"""A project's live settings: read with the default when unset, changed with an audit event and a stream event so open streams learn of it at once."""

from __future__ import annotations

from app.core.shared.clock import now
from app.modules.live.repositories import LiveStore
from app.modules.live.schemas import LiveSettings
from app.services.organization.audit import AuditKind, AuditTrail
from app.shared.db import DbSession

SETTINGS_CHANGED = "settings.changed"


class LiveSettingsService:
    def __init__(self, db: DbSession) -> None:
        self.store = LiveStore(db)
        self.audit = AuditTrail(db)

    def get(self, project_id: str) -> LiveSettings:
        row = self.store.setting(project_id)

        if row is None:
            return LiveSettings()

        return LiveSettings.model_validate(
            {"enabled": row.enabled, "audience": row.audience, "detail": row.detail}
        )

    def put(
        self,
        organization_id: str,
        project_id: str,
        person_id: str,
        wanted: LiveSettings,
    ) -> LiveSettings:
        before = self.get(project_id)

        if before == wanted:
            return before

        moment = now()
        self.store.put_setting(
            organization_id, project_id, wanted.model_dump(), person_id, moment
        )
        self.audit.record(
            organization_id,
            AuditKind.LIVE_SETTINGS_CHANGED,
            person_id,
            project_id,
            project_id=project_id,
            before=before.model_dump(),
            after=wanted.model_dump(),
        )
        self.store.record(
            organization_id,
            SETTINGS_CHANGED,
            project_id,
            {"project_id": project_id, **wanted.model_dump(), "at": moment.isoformat()},
            moment,
            project_id=project_id,
        )

        return wanted

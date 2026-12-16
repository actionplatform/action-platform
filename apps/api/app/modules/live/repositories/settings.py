from __future__ import annotations

from collections.abc import Collection
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.modules.live.models import LiveProjectSetting


class SettingRows:
    db: DbSession

    def setting(self, project_id: str) -> LiveProjectSetting | None:
        return self.db.get(LiveProjectSetting, project_id)

    def settings(self, project_ids: Collection[str]) -> dict[str, LiveProjectSetting]:
        if not project_ids:
            return {}

        rows = self.db.scalars(
            select(LiveProjectSetting).where(
                LiveProjectSetting.project_id.in_(list(project_ids))
            )
        )

        return {row.project_id: row for row in rows}

    def put_setting(
        self,
        organization_id: str,
        project_id: str,
        values: dict[str, object],
        person_id: str,
        at: datetime,
    ) -> LiveProjectSetting:
        row = self.setting(project_id)

        if row is None:
            row = LiveProjectSetting(
                project_id=project_id, organization_id=organization_id
            )
            self.db.add(row)

        for name, value in values.items():
            setattr(row, name, value)

        row.updated_by = person_id
        row.updated_at = at
        self.db.flush()

        return row

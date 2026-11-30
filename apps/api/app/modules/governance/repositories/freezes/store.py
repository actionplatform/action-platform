from __future__ import annotations

import json
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App, OrganizationSetting, Project, Release
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.governance.models import Freeze


class FreezeStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, organization_id: str, freeze_id: str) -> Freeze | None:
        row = self.db.get(Freeze, freeze_id)

        return (
            row if row is not None and row.organization_id == organization_id else None
        )

    def forget(self, organization_id: str) -> None:
        self.db.execute(delete(Freeze).where(Freeze.organization_id == organization_id))

    def of_organization(
        self, organization_id: str, enabled_only: bool = False
    ) -> list[Freeze]:
        query = select(Freeze).where(Freeze.organization_id == organization_id)

        if enabled_only:
            query = query.where(Freeze.enabled.is_(True))

        return list(self.db.scalars(query.order_by(Freeze.starts_at, Freeze.name)))

    def holding(self, organization_id: str, project_id: str) -> list[Freeze]:
        """The enabled freezes of the organization that reach `project_id`: organization-wide or its own."""
        return list(
            self.db.scalars(
                select(Freeze)
                .where(
                    Freeze.organization_id == organization_id,
                    Freeze.enabled.is_(True),
                    or_(Freeze.project_id.is_(None), Freeze.project_id == project_id),
                )
                .order_by(Freeze.starts_at)
            )
        )

    def create(
        self, organization_id: str, values: dict[str, Any], created_by: str | None
    ) -> Freeze:
        row = Freeze(
            id=new_id(),
            organization_id=organization_id,
            created_by=created_by,
            created_at=now(),
        )
        self.db.add(row)

        return self.update(row, values)

    def update(self, row: Freeze, values: dict[str, Any]) -> Freeze:
        for key, value in values.items():
            setattr(
                row,
                key,
                json.dumps(sorted(value))
                if key in ("criticalities", "app_ids")
                else value,
            )

        row.updated_at = now()
        self.db.flush()

        return row

    def delete(self, row: Freeze) -> None:
        self.db.delete(row)
        self.db.flush()

    @staticmethod
    def listed(row: Freeze, key: str) -> list[str]:
        try:
            found = json.loads(getattr(row, key) or "[]")
        except ValueError:
            return []

        return [str(v) for v in found] if isinstance(found, list) else []

    def timezone_of(self, organization_id: str) -> str:
        row = self.db.get(OrganizationSetting, organization_id)

        return row.timezone if row is not None and row.timezone else "UTC"

    def release_shape(self, app_id: str, version: str) -> str | None:
        """The shape of the release `version` names (`v1.2.3` or `1.2.3`), None when the platform does not know it."""
        bare = version.lstrip("v")

        return self.db.scalar(
            select(Release.shape).where(
                Release.app_id == app_id, Release.tag.in_((version, bare, f"v{bare}"))
            )
        )

    def apps_in(
        self, organization_id: str, project_id: str | None, app_ids: list[str]
    ) -> set[str]:
        """Those of `app_ids` that are apps of `project_id`, or of the organization when it is None."""
        if not app_ids:
            return set()

        query = (
            select(App.id)
            .join(Project, Project.id == App.project_id)
            .where(Project.organization_id == organization_id, App.id.in_(app_ids))
        )

        if project_id is not None:
            query = query.where(App.project_id == project_id)

        return set(self.db.scalars(query))

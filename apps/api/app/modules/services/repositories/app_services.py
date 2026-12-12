from __future__ import annotations

from sqlalchemy import select

from app.core.db.models import App
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.services.models import AppService
from app.shared.db import DbSession


class AppServiceStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of_app(self, app_id: str) -> list[AppService]:
        return list(
            self.db.scalars(
                select(AppService)
                .where(AppService.app_id == app_id)
                .order_by(AppService.kind)
            )
        )

    def get(self, app_id: str, kind: str) -> AppService | None:
        return self.db.scalar(
            select(AppService).where(
                AppService.app_id == app_id, AppService.kind == kind
            )
        )

    def apps_of_registry(self, registry_id: str) -> list[str]:
        return list(
            self.db.scalars(select(App.id).where(App.registry_id == registry_id))
        )

    def add(
        self, app_id: str, kind: str, provider: str, enabled_by: str | None
    ) -> AppService:
        row = AppService(
            id=new_id(),
            app_id=app_id,
            kind=kind,
            provider=provider,
            enabled_by=enabled_by,
            created_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def delete(self, row: AppService) -> None:
        self.db.delete(row)
        self.db.flush()

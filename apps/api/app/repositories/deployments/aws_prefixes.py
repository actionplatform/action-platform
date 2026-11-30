"""The scopes of an app whose AWS resources carry the prefix made before `ap-<org>--<app>-`."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AwsLegacyPrefix


class AwsLegacyPrefixes:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def of_app(self, app_id: str) -> dict[str, str]:
        """Each legacy scope of `app_id` with the prefix its resources carry."""
        rows = self.db.execute(
            select(AwsLegacyPrefix.stage, AwsLegacyPrefix.prefix).where(
                AwsLegacyPrefix.app_id == app_id
            )
        )

        return {stage: prefix for stage, prefix in rows}

    def of_scope(self, app_id: str, stage: str) -> str | None:
        return self.db.scalar(
            select(AwsLegacyPrefix.prefix).where(
                AwsLegacyPrefix.app_id == app_id, AwsLegacyPrefix.stage == stage
            )
        )

    def drop(self, app_id: str, stage: str) -> None:
        self.db.execute(
            delete(AwsLegacyPrefix).where(
                AwsLegacyPrefix.app_id == app_id, AwsLegacyPrefix.stage == stage
            )
        )

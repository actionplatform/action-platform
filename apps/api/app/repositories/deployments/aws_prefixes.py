"""The scopes of an app whose AWS resources carry the prefix made before `ap-<org>--<app>-`."""

from __future__ import annotations

from sqlalchemy import select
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

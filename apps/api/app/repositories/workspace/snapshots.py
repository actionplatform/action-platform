"""The snapshot of an app: one JSON row per registry entry with what its pages read, and when it was taken."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy import select

from app.core.db.models import AppSnapshot


class SnapshotStore:
    def __init__(self, database: Any) -> None:
        self.database = database

    def get(self, registry_id: str) -> tuple[dict, datetime] | None:
        with self.database.session() as s:
            row = s.get(AppSnapshot, registry_id)

            return (json.loads(row.data), row.taken_at) if row else None

    def get_many(self, registry_ids: Iterable[str]) -> dict[str, tuple[dict, datetime]]:
        ids = list(registry_ids)

        if not ids:
            return {}

        with self.database.session() as s:
            rows = s.scalars(
                select(AppSnapshot).where(AppSnapshot.registry_id.in_(ids))
            ).all()

            return {r.registry_id: (json.loads(r.data), r.taken_at) for r in rows}

    def set(self, registry_id: str, data: dict) -> None:
        with self.database.session() as s:
            row = s.get(AppSnapshot, registry_id)

            if row is None:
                row = AppSnapshot(registry_id=registry_id)
                s.add(row)

            row.data = json.dumps(data, default=str)
            s.commit()

    def delete(self, registry_id: str) -> None:
        with self.database.session() as s:
            row = s.get(AppSnapshot, registry_id)

            if row is not None:
                s.delete(row)
                s.commit()

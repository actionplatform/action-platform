"""The options a plugin stores per organization, and the last answer of its connection check."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import PluginCheck, PluginOption
from app.core.shared.clock import now


class PluginOptionStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def every(self) -> list[PluginOption]:
        return list(self.db.scalars(select(PluginOption)))

    def configured(self, organization_id: str, plugins: Collection[str]) -> set[str]:
        """The plugins among `plugins` that keep at least one option of their own for `organization_id`."""
        if not plugins:
            return set()

        return set(
            self.db.scalars(
                select(PluginOption.plugin)
                .where(
                    PluginOption.organization_id == organization_id,
                    PluginOption.plugin.in_(plugins),
                )
                .distinct()
            )
        )

    def get(self, organization_id: str, plugin: str, key: str) -> PluginOption | None:
        return self.db.get(PluginOption, (organization_id, plugin, key))

    def put(self, organization_id: str, plugin: str, key: str, raw: str) -> None:
        row = self.get(organization_id, plugin, key)

        if row is None:
            row = PluginOption(organization_id=organization_id, plugin=plugin, key=key)
            self.db.add(row)

        row.value = raw

    def remove(self, organization_id: str, plugin: str, key: str) -> None:
        self.db.execute(
            delete(PluginOption).where(
                PluginOption.organization_id == organization_id,
                PluginOption.plugin == plugin,
                PluginOption.key == key,
            )
        )

    def of_owner(self, plugin: str, owner: str) -> list[PluginOption]:
        return list(
            self.db.scalars(
                select(PluginOption).where(
                    PluginOption.plugin == plugin,
                    PluginOption.organization_id == owner,
                )
            )
        )

    def of_organizations(self, organization_ids: Collection[str]) -> list[PluginOption]:
        return list(
            self.db.scalars(
                select(PluginOption).where(
                    PluginOption.organization_id.in_(organization_ids)
                )
            )
        )

    def plugins_of(self, organization_ids: set[str]) -> list[str]:
        return list(
            self.db.scalars(
                select(PluginOption.plugin)
                .where(PluginOption.organization_id.in_(organization_ids))
                .distinct()
            )
        )

    def organizations_with_options(self) -> set[tuple[str, str]]:
        """(organization id, plugin) of every organization that saved options; the platform's own are left out."""
        return {
            (organization_id, plugin)
            for organization_id, plugin in self.db.execute(
                select(PluginOption.organization_id, PluginOption.plugin)
                .where(PluginOption.organization_id != "")
                .distinct()
            )
        }


class PluginCheckStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, organization_id: str, plugin: str) -> PluginCheck | None:
        return self.db.get(PluginCheck, (organization_id, plugin))

    def of(self, organization_id: str) -> list[PluginCheck]:
        return list(
            self.db.scalars(
                select(PluginCheck).where(
                    PluginCheck.organization_id == organization_id
                )
            )
        )

    def record(
        self, organization_id: str, plugin: str, status: str, detail: str, facts: str
    ) -> None:
        row = self.get(organization_id, plugin)

        if row is None:
            row = PluginCheck(organization_id=organization_id, plugin=plugin)
            self.db.add(row)

        row.status = status
        row.detail = detail
        row.facts = facts
        row.checked_at = now()

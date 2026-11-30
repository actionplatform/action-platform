"""Freezes: which windows hold a deploy now, and the readiness check a held deploy fails."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, tzinfo
from typing import Any

from action_platform.core.context import Check
from action_platform.core.rollout import validate_safety
from app.core.db import DbSession
from app.core.db.models import App, Freeze
from app.core.shared.clock import now, zone_of
from app.repositories.freezes import FreezeStore
from app.services.freezes.windows import Window, holding, local_of

CHECK_ID = "scope.freeze"


@dataclass(frozen=True)
class Hold:
    """The windows holding a deploy, when the last of them lifts (wall clock) and the zone it is read in."""

    windows: list[Window]
    lifts: datetime
    zone: str

    def check(self, stage: str) -> Check:
        names = ", ".join(w.name for w in self.windows)

        return Check(
            CHECK_ID,
            False,
            f"{names} {'holds' if len(self.windows) == 1 else 'hold'} deploys to {stage} until {self.lifts:%a %d %b %H:%M} ({self.zone})",
            level="static",
            fix="deploy once the freeze lifts, or ship a hotfix release: it waits for an approval",
        )


def held_for_approval(safety: dict[str, Any] | None) -> dict[str, Any]:
    """The safety of a hotfix deployed during a freeze: it waits in `awaiting_approval` before it ships, even on a first deploy."""
    return {
        **validate_safety(safety),
        "manual_approval": True,
        "skip_approval_on_first_deploy": False,
    }


class FreezesService:
    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.store = FreezeStore(db)

    def window(self, row: Freeze) -> Window:
        return Window(
            id=row.id,
            name=row.name,
            starts_at=row.starts_at,
            ends_at=row.ends_at,
            repeat=row.repeat,
            criticalities=frozenset(FreezeStore.listed(row, "criticalities")),
            app_ids=frozenset(FreezeStore.listed(row, "app_ids")),
            project_id=row.project_id,
            enabled=row.enabled,
        )

    def timezone(self, organization_id: str) -> str:
        return self.store.timezone_of(organization_id)

    def zone(self, organization_id: str) -> tzinfo:
        return zone_of(self.timezone(organization_id))

    def hold(
        self,
        app: App,
        organization_id: str,
        criticality: str,
        moment: datetime | None = None,
    ) -> Hold | None:
        """What holds a deploy of `app` to a scope of `criticality` at `moment` (naive UTC, now by default); None when nothing does."""
        moment = moment or now()
        zone = self.zone(organization_id)
        windows = holding(
            [
                self.window(r)
                for r in self.store.holding(organization_id, app.project_id)
            ],
            app.id,
            app.project_id,
            criticality,
            moment,
            zone,
        )

        if not windows:
            return None

        local = local_of(moment, zone)
        lifts = max(w.until(local) or local for w in windows)

        return Hold(windows, lifts, self.timezone(organization_id))

    def is_hotfix(self, app: App, version: str | None) -> bool:
        return (
            bool(version)
            and self.store.release_shape(app.id, version or "") == "hotfix"
        )

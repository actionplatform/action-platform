"""Freezes: the windows an organization or a project keeps, which of them hold a deploy now, and the readiness check a held deploy fails."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime, tzinfo
from typing import Any

from action_platform.core.context import Check
from action_platform.core.rollout import validate_safety
from action_platform.core.scopes import CRITICALITIES
from app.core.db import DbSession
from app.core.db.models import App
from app.core.errors import Frozen, Invalid, NotFound
from app.core.shared.clock import now, zone_of
from app.modules.governance.models import Freeze
from app.modules.governance.repositories.freezes import FreezeStore
from app.modules.governance.services.freezes.windows import (
    REPEATS,
    WEEK,
    Window,
    holding,
    local_of,
)

CHECK_ID = "scope.freeze"
MAX_NAME = 120
FIELDS = (
    "name",
    "starts_at",
    "ends_at",
    "repeat",
    "criticalities",
    "app_ids",
    "enabled",
)


@dataclass(frozen=True)
class Hold:
    """The windows holding a deploy, when the last of them lifts (wall clock) and the zone it is read in."""

    windows: list[Window]
    lifts: datetime
    zone: str

    def check(self, stage: str, hotfix: bool = False) -> Check:
        """The failed `scope.freeze` check: blocking, or a warning for a hotfix release, which passes and waits for an approval."""
        names = ", ".join(w.name for w in self.windows)
        detail = f"{names} {'holds' if len(self.windows) == 1 else 'hold'} deploys to {stage} until {self.lifts:%a %d %b %H:%M} ({self.zone})"

        if hotfix:
            return Check(
                CHECK_ID,
                False,
                detail,
                level="static",
                severity="warning",
                fix="a hotfix release passes: deploying it with a reason opens an approval request, and it ships once approved",
            )

        return Check(
            CHECK_ID,
            False,
            detail,
            level="static",
            fix="deploy once the freeze lifts, or cut a hotfix release from a hotfix/* branch: deploying it with a reason opens an approval request",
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

    def forget(self, organization_id: str) -> None:
        """Every freeze of an organization that leaves the platform."""
        self.store.forget(organization_id)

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

    def keeps(
        self,
        app: App,
        organization_id: str,
        scope: str,
        before: str,
        after: str | None,
    ) -> None:
        """A scope a freeze holds now stays held: changing its criticality to one no freeze on now holds, or removing it (`after` None), answers 409 (code `frozen`) until the freeze lifts."""
        if after == before:
            return

        hold = self.hold(app, organization_id, before)

        if hold is None:
            return

        if after is not None and self.hold(app, organization_id, after) is not None:
            return

        check = hold.check(scope)
        change = (
            f"removing {scope}"
            if after is None
            else f"changing {scope} from {before} to {after}"
        )

        raise Frozen(
            f"{check.id}: {check.detail}; {change} would take it out of the freeze, so it waits until the freeze lifts"
        )

    def holding(
        self, app: App, organization_id: str, scopes: Iterable[Any]
    ) -> dict[str, Hold]:
        """What holds each of `scopes` (with `name` and `criticality`) now; a scope no freeze holds is left out."""
        found = {
            scope.name: self.hold(app, organization_id, scope.criticality)
            for scope in scopes
        }

        return {name: hold for name, hold in found.items() if hold is not None}

    def keeps_up(
        self, app: App, organization_id: str, scope: str, criticality: str
    ) -> None:
        """A scope a freeze holds now is not torn down: 409 (code `frozen`) until the freeze lifts."""
        hold = self.hold(app, organization_id, criticality)

        if hold is None:
            return

        check = hold.check(scope)

        raise Frozen(
            f"{check.id}: {check.detail}; tearing {scope} down waits until the freeze lifts"
        )

    @staticmethod
    def keeps_targets(
        holds: dict[str, Hold], touched: Iterable[str], change: str
    ) -> None:
        """A deploy target serving a scope a freeze holds now stays as it is: `change`, which adds, repoints, edits or removes a target serving a scope of `touched`, answers 409 (code `frozen`) until the freeze lifts."""
        reached = set(touched)
        held = [name for name in holds if name in reached]

        if not held:
            return

        check = holds[held[0]].check(", ".join(held))

        raise Frozen(
            f"{check.id}: {check.detail}; {change} changes how {', '.join(held)} {'is' if len(held) == 1 else 'are'} deployed, so it waits until the freeze lifts"
        )

    def is_hotfix(self, app: App, version: str | None) -> bool:
        return (
            bool(version)
            and self.store.release_shape(app.id, version or "") == "hotfix"
        )

    def marked(
        self,
        app: App,
        organization_id: str,
        tag: str,
        rows: list[dict[str, Any]],
        criticalities: dict[str, str],
    ) -> list[dict[str, Any]]:
        """The readiness `rows` of the release `tag` with the `scope.freeze` check of each stage a freeze holds now; a blocking one marks a checked row blocked."""
        hotfix = self.is_hotfix(app, tag)
        marked = []

        for row in rows:
            criticality = criticalities.get(row["stage"])
            hold = self.hold(app, organization_id, criticality) if criticality else None

            if hold is None:
                marked.append(row)

                continue

            check = hold.check(row["stage"], hotfix)
            row = {**row, "checks": [*row["checks"], asdict(check)]}

            if check.blocking and row["verdict"] != "pending":
                row = {**row, "ok": False, "verdict": "blocked"}

            marked.append(row)

        return marked

    def of(self, organization_id: str) -> list[Freeze]:
        return self.store.of_organization(organization_id)

    def get(self, organization_id: str, freeze_id: str) -> Freeze:
        row = self.store.get(organization_id, freeze_id)

        if row is None:
            raise NotFound("freeze not found")

        return row

    def create(
        self,
        organization_id: str,
        project_id: str | None,
        body: dict[str, Any],
        user_id: str | None,
    ) -> Freeze:
        values = self._values(organization_id, project_id, body)

        return self.store.create(
            organization_id, {**values, "project_id": project_id}, user_id
        )

    def update(self, row: Freeze, changes: dict[str, Any]) -> Freeze:
        current = {k: getattr(row, k) for k in FIELDS}
        current["criticalities"] = FreezeStore.listed(row, "criticalities")
        current["app_ids"] = FreezeStore.listed(row, "app_ids")
        merged = {**current, **{k: v for k, v in changes.items() if k in FIELDS}}

        return self.store.update(
            row, self._values(row.organization_id, row.project_id, merged)
        )

    def delete(self, row: Freeze) -> None:
        self.store.delete(row)

    def view(self, row: Freeze) -> dict[str, Any]:
        return {
            "id": row.id,
            "name": row.name,
            "starts_at": row.starts_at,
            "ends_at": row.ends_at,
            "repeat": row.repeat,
            "criticalities": FreezeStore.listed(row, "criticalities"),
            "app_ids": FreezeStore.listed(row, "app_ids"),
            "project_id": row.project_id,
            "enabled": row.enabled,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    def _values(
        self, organization_id: str, project_id: str | None, body: dict[str, Any]
    ) -> dict[str, Any]:
        """The columns of a freeze from `body`, refused when they do not make a window: a name, an end after the start, a weekly window of at most seven days, a known criticality, apps of the organization (of the project, for a project's freeze)."""
        name = str(body.get("name") or "").strip()

        if not name or len(name) > MAX_NAME:
            raise Invalid(f"a freeze has a name of 1 to {MAX_NAME} characters")

        zone = self.zone(organization_id)
        starts, ends = (self._wall(body.get(k), zone) for k in ("starts_at", "ends_at"))
        repeat = body.get("repeat") or "none"

        if repeat not in REPEATS:
            raise Invalid(f"repeat is one of {', '.join(REPEATS)}")

        if ends <= starts:
            raise Invalid("a freeze ends after it starts")

        if repeat == "weekly" and ends - starts > WEEK:
            raise Invalid("a weekly freeze lasts at most seven days")

        criticalities = sorted(set(body.get("criticalities") or []))
        unknown = [c for c in criticalities if c not in CRITICALITIES]

        if not criticalities or unknown:
            raise Invalid(
                f"a freeze holds at least one criticality of {', '.join(CRITICALITIES)}"
            )

        app_ids = sorted(set(body.get("app_ids") or []))
        missing = set(app_ids) - self.store.apps_in(
            organization_id, project_id, app_ids
        )

        if missing:
            raise Invalid(
                f"not an app of the {'project' if project_id else 'organization'}: {', '.join(sorted(missing))}"
            )

        return {
            "name": name,
            "starts_at": starts,
            "ends_at": ends,
            "repeat": repeat,
            "criticalities": criticalities,
            "app_ids": app_ids,
            "enabled": bool(body.get("enabled", True)),
        }

    @staticmethod
    def _wall(value: Any, zone: tzinfo) -> datetime:
        """A wall-clock time in `zone`, to the minute; an instant with an offset is read in `zone`."""
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value)
            except ValueError as e:
                raise Invalid(f"not a date and time: {value}") from e

        if not isinstance(value, datetime):
            raise Invalid("a freeze has a start and an end")

        if value.tzinfo is not None:
            value = value.astimezone(zone).replace(tzinfo=None)

        return value.replace(second=0, microsecond=0)

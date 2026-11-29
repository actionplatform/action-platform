"""Each change run of an app: what it commits, the issue, branch and pull request it opened, the steps it went through and where it stopped."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import ChangeRun
from app.core.shared.clock import now

ACTIVE = ("queued", "running", "waiting_ci", "releasing", "deploying")
WAITING = ("waiting_ci", "releasing", "deploying")
ENDED = ("open", "blocked", "failed", "done")


def events_of(row: ChangeRun) -> list[dict[str, Any]]:
    try:
        return list(json.loads(row.events or "[]"))
    except ValueError:
        return []


def files_of(row: ChangeRun) -> list[str]:
    try:
        return list(json.loads(row.files or "[]"))
    except ValueError:
        return []


class ChangeRuns:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get(self, run_id: str) -> ChangeRun | None:
        return self.db.get(ChangeRun, run_id)

    def of_app(self, app_id: str, run_id: str) -> ChangeRun | None:
        row = self.get(run_id)

        return row if row is not None and row.app_id == app_id else None

    def active(self, app_id: str) -> ChangeRun | None:
        return self.db.scalar(select(ChangeRun).where(ChangeRun.active_key == app_id))

    def recent(self, app_id: str, limit: int = 10) -> list[ChangeRun]:
        return list(
            self.db.scalars(
                select(ChangeRun)
                .where(ChangeRun.app_id == app_id)
                .order_by(ChangeRun.created_at.desc())
                .limit(limit)
            )
        )

    def create(
        self,
        run_id: str,
        organization_id: str,
        app_id: str,
        user_id: str | None,
        mode: str,
        overlay: str | None,
        title: str,
        files: list[str],
        release: bool,
        scope: str | None,
    ) -> ChangeRun:
        row = ChangeRun(
            id=run_id,
            organization_id=organization_id,
            app_id=app_id,
            user_id=user_id,
            mode=mode,
            status="queued",
            active_key=app_id,
            overlay=overlay,
            title=title,
            files=json.dumps(files),
            release=release,
            scope=scope,
            events="[]",
        )
        self.db.add(row)
        self.db.flush()

        return row

    def step(self, row: ChangeRun, step: str, detail: str = "") -> None:
        row.events = json.dumps(
            [
                *events_of(row),
                {"at": now().isoformat(), "step": step, "detail": detail},
            ]
        )

    def update(
        self, run_id: str, step: str = "", detail: str = "", **fields: Any
    ) -> None:
        row = self.get(run_id)

        if row is None:
            return

        for key, value in fields.items():
            setattr(row, key, value)

        if step:
            self.step(row, step, detail)

        self.db.flush()

    def wait(
        self,
        run_id: str,
        status: str,
        check_at: datetime,
        step: str = "",
        detail: str = "",
    ) -> None:
        row = self.get(run_id)

        if row is None:
            return

        if row.status != status or row.waiting_since is None:
            row.waiting_since = now()

        row.status = status
        row.next_check_at = check_at

        if step:
            self.step(row, step, detail)

        self.db.flush()

    def end(self, run_id: str, status: str, reason: str, step: str = "") -> None:
        row = self.get(run_id)

        if row is None:
            return

        row.status = status
        row.reason = reason
        row.active_key = None
        row.next_check_at = None
        row.finished_at = now()
        self.step(row, step or status, reason)
        self.db.flush()

    def due(self, at: datetime) -> list[ChangeRun]:
        return list(
            self.db.scalars(
                select(ChangeRun).where(
                    ChangeRun.status.in_(WAITING), ChangeRun.next_check_at <= at
                )
            )
        )

    def waiting_ci_of(self, app_ids: list[str]) -> list[ChangeRun]:
        return list(
            self.db.scalars(
                select(ChangeRun).where(
                    ChangeRun.status == "waiting_ci", ChangeRun.app_id.in_(app_ids)
                )
            )
        )


__all__ = ["ACTIVE", "ENDED", "WAITING", "ChangeRuns", "events_of", "files_of"]

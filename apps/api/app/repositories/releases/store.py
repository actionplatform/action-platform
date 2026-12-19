"""The platform's releases: one row per tag of an app, whatever named it first — a release cut here, the code host, a tag seen in the clone."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from action_platform.core.release.tags import join_tag, split_tag
from action_platform.core.scopes import shape_of
from app.core.db.models import Release
from app.core.shared.clock import now

SYNC_REFRESH_SECONDS = 300

HOST_FIELDS = ("name", "body", "url", "author", "prerelease", "draft", "published_at")


class ReleaseStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def newest_published(self, app_id: str) -> tuple[str, str] | None:
        """The tag and version of the app's newest release that is not a draft."""
        row = self.db.execute(
            select(Release.tag, Release.version)
            .where(Release.app_id == app_id, Release.draft.is_(False))
            .order_by(Release.published_at.desc().nullslast(), Release.synced_at.desc())
            .limit(1)
        ).first()

        return (row[0], row[1]) if row else None

    def get(self, app_id: str, tag: str) -> Release | None:
        return self.db.scalar(
            select(Release).where(Release.app_id == app_id, Release.tag == tag)
        )

    def by_version(self, app_id: str, version: str) -> list[Release]:
        """Every release of the app at `version`, whichever component it belongs to."""
        return list(
            self.db.scalars(
                select(Release)
                .where(Release.app_id == app_id, Release.version == version)
                .order_by(Release.tag)
            )
        )

    def page(self, app_id: str, offset: int, limit: int) -> list[Release]:
        return list(
            self.db.scalars(
                select(Release)
                .where(Release.app_id == app_id)
                .order_by(
                    Release.published_at.desc().nullslast(), Release.synced_at.desc()
                )
                .offset(offset)
                .limit(limit)
            )
        )

    def count(self, app_id: str) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(Release)
                .where(Release.app_id == app_id)
            )
            or 0
        )

    def newest_first(self, app_id: str) -> list[Release]:
        return list(
            self.db.scalars(
                select(Release)
                .where(Release.app_id == app_id)
                .order_by(Release.published_at.desc())
            )
        )

    def ensure(
        self,
        app_id: str,
        tag: str,
        source: str,
        sha: str | None = None,
        **fields: Any,
    ) -> Release:
        """The row for `tag`, created when missing. A host or the platform overrides what git alone knew; git never overrides a host."""
        row = self.get(app_id, tag)
        component, version = split_tag(tag)
        shape = fields.pop("shape", None)

        created = row is None

        if row is None:
            row = Release(
                id=str(uuid.uuid4()),
                app_id=app_id,
                tag=tag,
                component=component,
                version=version,
                source=source,
                prerelease="-" in version,
                draft=False,
                shape=shape or shape_of(version),
            )
            self.db.add(row)

        row.component = component
        row.version = version

        if shape:
            row.shape = shape

        if sha and (not row.sha or source != "git"):
            row.sha = sha

        if source != "git" or row.source == "git":
            row.source = source if source != "git" else row.source

            for key, value in fields.items():
                if key in HOST_FIELDS and value is not None:
                    setattr(row, key, value)

        current = now()

        if created or self.db.is_modified(row) or self._stale(row, current):
            row.synced_at = current

        self.db.flush()

        return row

    @staticmethod
    def _stale(row: Release, current: datetime) -> bool:
        if row.synced_at is None:
            return True

        return (current - row.synced_at).total_seconds() > SYNC_REFRESH_SECONDS

    def from_tags(self, app_id: str, tags: list[dict[str, Any]]) -> int:
        """Every tag of the clone as a row — the source that catches what no host names."""
        for t in sorted(tags, key=lambda t: t["tag"]):
            self.ensure(
                app_id,
                t["tag"],
                "git",
                sha=t.get("sha"),
                published_at=self._date(t.get("date")),
            )

        return len(tags)

    def for_version(
        self, app_id: str, component: str, version: str, sha: str | None = None
    ) -> Release:
        return self.ensure(app_id, join_tag(component, version), "git", sha=sha)

    @staticmethod
    def _date(value: Any) -> datetime | None:
        if not value:
            return None

        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return None

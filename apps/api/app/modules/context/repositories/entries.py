from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.context.models import ContextEntry

SAVED = "saved"
PROPOSED = "proposed"


@dataclass(frozen=True)
class Owner:
    """What an entry belongs to: one project, or one app (`app_id` set)."""

    organization_id: str
    project_id: str | None = None
    app_id: str | None = None


class EntryStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def _of(self, owner: Owner, state: str = SAVED):
        query = select(ContextEntry).where(
            ContextEntry.organization_id == owner.organization_id,
            ContextEntry.state == state,
        )

        if owner.app_id is not None:
            return query.where(ContextEntry.app_id == owner.app_id)

        return query.where(
            ContextEntry.project_id == owner.project_id, ContextEntry.app_id.is_(None)
        )

    def find(
        self, owner: Owner, text: str | None = None, tag: str | None = None
    ) -> list[ContextEntry]:
        """The owner's entries, newest change first: `text` matched case-insensitively in the title or the body, `tag` among the tags."""
        query = self._of(owner)

        if text:
            query = query.where(
                or_(
                    ContextEntry.title.icontains(text, autoescape=True),
                    ContextEntry.body.icontains(text, autoescape=True),
                )
            )

        if tag:
            query = query.where(
                ContextEntry.tags.contains(json.dumps(tag), autoescape=True)
            )

        return list(
            self.db.scalars(
                query.order_by(ContextEntry.updated_at.desc(), ContextEntry.id)
            )
        )

    def get(
        self, owner: Owner, entry_id: str, state: str = SAVED
    ) -> ContextEntry | None:
        return self.db.scalars(
            self._of(owner, state).where(ContextEntry.id == entry_id)
        ).one_or_none()

    def proposals(self, owner: Owner) -> list[ContextEntry]:
        """The owner's proposed entries, newest first."""
        return list(
            self.db.scalars(
                self._of(owner, PROPOSED).order_by(
                    ContextEntry.created_at.desc(), ContextEntry.id
                )
            )
        )

    def create(
        self,
        owner: Owner,
        title: str,
        body: str,
        tags: list[str],
        user_id: str | None,
        state: str = SAVED,
        session_id: str | None = None,
    ) -> ContextEntry:
        moment = now()
        row = ContextEntry(
            id=new_id(),
            organization_id=owner.organization_id,
            project_id=None if owner.app_id else owner.project_id,
            app_id=owner.app_id,
            title=title,
            body=body,
            tags=json.dumps(tags),
            state=state,
            session_id=session_id,
            created_by=user_id,
            updated_by=user_id,
            created_at=moment,
            updated_at=moment,
        )
        self.db.add(row)
        self.db.flush()

        return row

    def update(
        self,
        row: ContextEntry,
        user_id: str | None,
        title: str | None = None,
        body: str | None = None,
        tags: list[str] | None = None,
        state: str | None = None,
    ) -> ContextEntry:
        if title is not None:
            row.title = title

        if body is not None:
            row.body = body

        if tags is not None:
            row.tags = json.dumps(tags)

        if state is not None:
            row.state = state

        row.updated_by = user_id
        row.updated_at = now()
        self.db.flush()

        return row

    def delete(self, row: ContextEntry) -> None:
        self.db.delete(row)
        self.db.flush()

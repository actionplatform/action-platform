from __future__ import annotations

import json
from typing import Any

from app.core.db import DbSession
from app.core.errors import NotFound, ServiceError
from app.modules.context.models import ContextEntry
from app.modules.context.repositories import PROPOSED, SAVED, EntryStore, Owner

MAX_BODY = 8 * 1024


class BodyTooLarge(ServiceError):
    """A body over `MAX_BODY` bytes once encoded as UTF-8."""

    status = 413
    code = "context_too_large"


def _checked(body: str) -> str:
    size = len(body.encode("utf-8"))

    if size > MAX_BODY:
        raise BodyTooLarge(
            f"the body is {size} bytes; a context entry holds at most {MAX_BODY} bytes (8 KB): split it into several entries"
        )

    return body


def _unique(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tags))


class ContextService:
    def __init__(self, db: DbSession) -> None:
        self.store = EntryStore(db)

    def find(
        self, owner: Owner, text: str | None = None, tag: str | None = None
    ) -> list[ContextEntry]:
        return self.store.find(
            owner, (text or "").strip() or None, (tag or "").strip().lower() or None
        )

    def get(self, owner: Owner, entry_id: str) -> ContextEntry:
        row = self.store.get(owner, entry_id)

        if row is None:
            raise NotFound("context entry not found")

        return row

    def create(
        self,
        owner: Owner,
        title: str,
        body: str,
        tags: list[str],
        user_id: str | None,
    ) -> ContextEntry:
        return self.store.create(owner, title, _checked(body), _unique(tags), user_id)

    def update(
        self, row: ContextEntry, values: dict[str, Any], user_id: str | None
    ) -> ContextEntry:
        body = values.get("body")
        tags = values.get("tags")

        return self.store.update(
            row,
            user_id,
            title=values.get("title"),
            body=None if body is None else _checked(body),
            tags=None if tags is None else _unique(tags),
        )

    def delete(self, row: ContextEntry) -> None:
        self.store.delete(row)

    def propose(
        self,
        owner: Owner,
        title: str,
        body: str,
        user_id: str | None,
        session_id: str | None,
    ) -> ContextEntry:
        """A proposed entry: kept apart from the saved ones until a person saves it."""
        return self.store.create(
            owner, title, _checked(body), [], user_id, PROPOSED, session_id
        )

    def proposals(self, owner: Owner) -> list[ContextEntry]:
        return self.store.proposals(owner)

    def proposal(self, owner: Owner, entry_id: str) -> ContextEntry:
        row = self.store.get(owner, entry_id, PROPOSED)

        if row is None:
            raise NotFound("proposed context entry not found")

        return row

    def save(
        self, row: ContextEntry, values: dict[str, Any], user_id: str | None
    ) -> ContextEntry:
        """Save a proposed entry, with the person's edits, into the saved ones."""
        body = values.get("body")
        tags = values.get("tags")

        return self.store.update(
            row,
            user_id,
            title=values.get("title"),
            body=None if body is None else _checked(body),
            tags=None if tags is None else _unique(tags),
            state=SAVED,
        )

    def brief(self, owner: Owner) -> list[str]:
        """The owner's entries as Markdown lines for a context prompt, one subsection each."""
        lines: list[str] = []

        for row in self.store.find(owner):
            tags = json.loads(row.tags or "[]")
            lines += [f"### {' '.join(row.title.split())}", ""]

            if tags:
                lines += ["Tags: " + ", ".join(f"`{t}`" for t in tags), ""]

            if row.body.strip():
                lines += [row.body.strip(), ""]

        return lines

    @staticmethod
    def view(row: ContextEntry) -> dict[str, Any]:
        return {
            "id": row.id,
            "project_id": row.project_id,
            "app_id": row.app_id,
            "title": row.title,
            "body": row.body,
            "tags": json.loads(row.tags or "[]"),
            "state": row.state,
            "session_id": row.session_id,
            "created_by": row.created_by,
            "updated_by": row.updated_by,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

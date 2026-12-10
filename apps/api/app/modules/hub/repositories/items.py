from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.hub.models import HubItem, Kind, Visibility


@dataclass(frozen=True)
class Owner:
    """Where an item is visible: the organization, one project (`project_id`) or one app (`project_id` and `app_id`)."""

    organization_id: str
    project_id: str | None = None
    app_id: str | None = None

    @property
    def scope(self) -> Visibility:
        if self.app_id is not None:
            return Visibility.APP

        if self.project_id is not None:
            return Visibility.PROJECT

        return Visibility.ORGANIZATION

    @property
    def id(self) -> str:
        return self.app_id or self.project_id or self.organization_id


class ItemStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def create(
        self,
        owner: Owner,
        kind: Kind,
        slug: str,
        name: str,
        user_id: str | None,
        description: str = "",
        tags: list[str] | None = None,
    ) -> HubItem:
        row = HubItem(
            id=new_id(),
            organization_id=owner.organization_id,
            project_id=owner.project_id,
            app_id=owner.app_id,
            owner_id=owner.id,
            scope=owner.scope.value,
            kind=kind.value,
            slug=slug,
            name=name,
            description=description,
            tags=json.dumps(tags or []),
            created_by=user_id,
            created_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def get(self, organization_id: str, item_id: str) -> HubItem | None:
        return self.db.scalars(
            select(HubItem).where(
                HubItem.organization_id == organization_id, HubItem.id == item_id
            )
        ).one_or_none()

    def by_slug(self, owner: Owner, kind: Kind, slug: str) -> HubItem | None:
        return self.db.scalars(
            select(HubItem).where(
                HubItem.organization_id == owner.organization_id,
                HubItem.scope == owner.scope.value,
                HubItem.owner_id == owner.id,
                HubItem.kind == kind.value,
                HubItem.slug == slug,
            )
        ).one_or_none()

    def find(
        self,
        organization_id: str,
        kind: Kind | None = None,
        scope: Visibility | None = None,
        archived: bool = False,
        text: str | None = None,
    ) -> list[HubItem]:
        """The organization's items; `text` matches the slug, name, description or tags, case ignored."""
        query = select(HubItem).where(HubItem.organization_id == organization_id)

        if text:
            query = query.where(
                or_(
                    *(
                        column.icontains(text, autoescape=True)
                        for column in (
                            HubItem.slug,
                            HubItem.name,
                            HubItem.description,
                            HubItem.tags,
                        )
                    )
                )
            )

        if kind is not None:
            query = query.where(HubItem.kind == kind.value)

        if scope is not None:
            query = query.where(HubItem.scope == scope.value)

        if not archived:
            query = query.where(HubItem.archived_at.is_(None))

        return list(self.db.scalars(query.order_by(HubItem.slug, HubItem.id)))

    def archive(self, row: HubItem) -> HubItem:
        row.archived_at = now()
        self.db.flush()

        return row

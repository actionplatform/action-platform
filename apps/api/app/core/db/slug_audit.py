"""The organization slugs, retired slugs and app names that cannot be told apart in a resource name."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db.models import App, Organization, OrganizationSlugAlias
from app.core.shared.ids import hyphens_ok


@dataclass(frozen=True)
class SlugFinding:
    kind: str
    id: str
    value: str


def ambiguous_slugs(db: Session) -> list[SlugFinding]:
    rows = [
        *(
            ("organization", id, value)
            for id, value in db.execute(select(Organization.id, Organization.slug))
        ),
        *(
            ("retired organization slug", id, value)
            for id, value in db.execute(
                select(
                    OrganizationSlugAlias.organization_id, OrganizationSlugAlias.slug
                )
            )
        ),
        *(("app", id, value) for id, value in db.execute(select(App.id, App.name))),
    ]

    return [SlugFinding(*row) for row in rows if not hyphens_ok(row[2])]

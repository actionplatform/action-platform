from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import App, OrganizationSetting, Project, RegistryEntry


class DirectoryRows:
    """What live reads of the projects, apps and organization settings other contexts own."""

    db: DbSession

    def repositories(self, organization_id: str) -> list[tuple[str, str]]:
        """(git URL, project id) of every app of the organization that is not archived."""
        rows = self.db.execute(
            select(RegistryEntry.url, Project.id)
            .join(App, App.registry_id == RegistryEntry.id)
            .join(Project, Project.id == App.project_id)
            .where(
                Project.organization_id == organization_id,
                App.archived_at.is_(None),
                Project.archived_at.is_(None),
            )
        )

        return [(url, project_id) for url, project_id in rows]

    def project(self, organization_id: str, project_id: str) -> Project | None:
        return self.db.scalars(
            select(Project).where(
                Project.organization_id == organization_id,
                Project.id == project_id,
                Project.archived_at.is_(None),
            )
        ).one_or_none()

    def projects(
        self, organization_id: str, ids: Collection[str] | None = None
    ) -> list[Project]:
        """The organization's projects that are not archived, or only `ids` among them."""
        query = select(Project).where(
            Project.organization_id == organization_id,
            Project.archived_at.is_(None),
        )

        if ids is not None:
            query = query.where(Project.id.in_(list(ids)))

        return list(self.db.scalars(query.order_by(Project.name, Project.id)))

    def projects_by_id(self, ids: Collection[str]) -> dict[str, Project]:
        if not ids:
            return {}

        rows = self.db.scalars(select(Project).where(Project.id.in_(list(ids))))

        return {row.id: row for row in rows}

    def retention_days(self, organization_id: str) -> int | None:
        return self.db.scalar(
            select(OrganizationSetting.live_retention_days).where(
                OrganizationSetting.organization_id == organization_id
            )
        )

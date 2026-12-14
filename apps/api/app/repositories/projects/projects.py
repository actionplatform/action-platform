"""Projects and the apps inside them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, false, or_, select

from app.core.db.models import (
    App,
    Organization,
    Project,
    RegistryEntry,
)
from app.core.shared.clock import now
from app.core.shared.ids import new_id, slugify
from app.repositories.base import (
    DirectoryError,
)
from app.repositories.organization.teams import TeamsReads
from app.repositories.projects.archived import active_apps


@dataclass(frozen=True)
class ProjectReach:
    """The projects a caller reaches: in `organizations`, every one of those they administer and, elsewhere, those their `teams` own; only `project_id` when a token is limited to it."""

    organizations: frozenset[str]
    administered: frozenset[str]
    teams: frozenset[str]
    project_id: str | None = None


class ProjectsReads(TeamsReads):
    def repositories_of(self, organization_id: str) -> list[tuple[str, str]]:
        """(registry id, project name) of every app of the organization."""
        return [
            (registry_id, project_name)
            for registry_id, project_name in self.db.execute(
                select(App.registry_id, Project.name)
                .join(Project, Project.id == App.project_id)
                .where(Project.organization_id == organization_id)
            )
        ]

    def repository_urls_in(self, organization_ids: list[str]) -> list[str]:
        """The git URL of every app of these organizations."""
        if not organization_ids:
            return []

        return list(
            self.db.scalars(
                select(RegistryEntry.url)
                .join(App, App.registry_id == RegistryEntry.id)
                .join(Project, Project.id == App.project_id)
                .where(Project.organization_id.in_(organization_ids))
                .distinct()
            )
        )

    def project_named(self, organization_id: str, name: str) -> Project | None:
        return self.db.scalar(
            select(Project).where(
                Project.organization_id == organization_id, Project.name == name
            )
        )

    def due_for_sync(self, at: datetime, limit: int) -> list[tuple[App, str]]:
        """Up to `limit` apps whose next sync is due at `at`, never synced first, with their organization id."""
        return [
            (app, organization_id)
            for app, organization_id in self.db.execute(
                select(App, Project.organization_id)
                .join(Project, Project.id == App.project_id)
                .where(
                    or_(App.next_sync_at.is_(None), App.next_sync_at <= at),
                    active_apps(),
                )
                .order_by(App.next_sync_at.is_not(None), App.next_sync_at)
                .limit(limit)
            )
        ]

    def apps_with_organization(self) -> list[tuple[App, str]]:
        """Every active app with the id of the organization its project belongs to."""
        return [
            (app, organization_id)
            for app, organization_id in self.db.execute(
                select(App, Project.organization_id)
                .join(Project, Project.id == App.project_id)
                .where(active_apps())
            )
        ]

    def app_of_registry(self, registry_id: str) -> App | None:
        return self.db.scalar(select(App).where(App.registry_id == registry_id))

    def first_app_names(self, organization_id: str) -> tuple[str, str] | None:
        """(project slug, app name) of the organization's first app by slug then name; None when it has none."""
        found = self.db.execute(
            select(Project.slug, App.name)
            .join(App, App.project_id == Project.id)
            .where(Project.organization_id == organization_id)
            .order_by(Project.slug, App.name)
        ).first()

        return (found[0], found[1]) if found else None

    def project_of(self, app: App) -> Project | None:
        return self.db.get(Project, app.project_id)

    def repository_url(self, app: App) -> str:
        """The url the platform clones `app` from; empty when it keeps none."""
        return (
            self.db.scalar(
                select(RegistryEntry.url).where(RegistryEntry.id == app.registry_id)
            )
            or ""
        )

    def placement(
        self, registry_id: str
    ) -> tuple[App | None, Project | None, Organization | None]:
        """The app the platform keeps under `registry_id`, its project and its organization; None for each the platform does not know."""
        app = self.app_of_registry(registry_id)
        project = self.db.get(Project, app.project_id) if app is not None else None
        organization = (
            self.db.get(Organization, project.organization_id)
            if project is not None
            else None
        )

        return app, project, organization

    @staticmethod
    def reachable(reach: ProjectReach) -> Select[Project]:
        """The projects within `reach`, by organization name then project name."""
        query = (
            select(Project)
            .join(Organization, Organization.id == Project.organization_id)
            .where(
                Project.organization_id.in_(reach.organizations),
                or_(
                    Project.organization_id.in_(reach.administered),
                    Project.team_id.in_(reach.teams) if reach.teams else false(),
                ),
            )
            .order_by(Organization.name, Project.name)
        )

        if reach.project_id:
            query = query.where(Project.id == reach.project_id)

        return query

    def sources_of(self, registry_ids: list[str]) -> dict[str, tuple[str, str]]:
        """registry id → (clone URL, default branch) as stored for each app."""
        if not registry_ids:
            return {}

        return {
            r.id: (r.url, r.default_branch)
            for r in self.db.scalars(
                select(RegistryEntry).where(RegistryEntry.id.in_(registry_ids))
            )
        }

    def apps_by_project(
        self, project_ids: list[str], app_id: str | None = None
    ) -> dict[str, list[App]]:
        """project id → its apps, newest first; only `app_id` when given."""
        found: dict[str, list[App]] = {}

        if not project_ids:
            return found

        query = (
            select(App)
            .where(App.project_id.in_(project_ids))
            .order_by(App.created_at.desc())
        )

        if app_id:
            query = query.where(App.id == app_id)

        for app in self.db.scalars(query):
            found.setdefault(app.project_id, []).append(app)

        return found

    def projects_of(
        self, organization_id: str, project_id: str | None = None
    ) -> list[Project]:
        query = (
            select(Project)
            .where(Project.organization_id == organization_id)
            .order_by(Project.name)
        )

        if project_id:
            query = query.where(Project.id == project_id)

        return list(self.db.scalars(query))

    def project(self, organization_id: str, project_id: str) -> Project | None:
        return self.db.scalar(
            select(Project).where(
                Project.id == project_id, Project.organization_id == organization_id
            )
        )

    def project_by_ref(self, organization_id: str, ref: str) -> list[Project]:
        """The projects of the organization whose id or slug is `ref`."""
        return list(
            self.db.scalars(
                select(Project).where(
                    Project.organization_id == organization_id,
                    or_(Project.id == ref, Project.slug == ref),
                )
            )
        )

    def apps_of(self, project_id: str, app_id: str | None = None) -> list[App]:
        query = (
            select(App)
            .where(App.project_id == project_id)
            .order_by(App.created_at.desc())
        )

        if app_id:
            query = query.where(App.id == app_id)

        return list(self.db.scalars(query))

    def active_apps_of(self, project_id: str) -> list[App]:
        """The apps of the project that are not archived, none when the project is."""
        return list(
            self.db.scalars(
                select(App)
                .join(Project, Project.id == App.project_id)
                .where(App.project_id == project_id, active_apps())
                .order_by(App.created_at.desc())
            )
        )

    def app(self, project_id: str, app_id: str) -> App | None:
        return self.db.scalar(
            select(App).where(App.id == app_id, App.project_id == project_id)
        )

    def app_by_registry_id(self, registry_id: str) -> tuple[App, Project] | None:
        row = self.db.execute(
            select(App, Project)
            .join(Project, Project.id == App.project_id)
            .where(App.registry_id == registry_id)
        ).first()

        return (row[0], row[1]) if row else None

    def apps_of_registry(self, registry_id: str) -> list[tuple[App, str]]:
        """Every app registered on the entry, with its organization id."""
        rows = self.db.execute(
            select(App, Project.organization_id)
            .join(Project, Project.id == App.project_id)
            .where(App.registry_id == registry_id)
            .order_by(App.created_at)
        ).all()

        return [(row[0], row[1]) for row in rows]

    def app_by_id(self, app_id: str) -> tuple[App, Project] | None:
        row = self.db.execute(
            select(App, Project)
            .join(Project, Project.id == App.project_id)
            .where(App.id == app_id)
        ).first()

        return (row[0], row[1]) if row else None

    def registry_ids_for_urls(self, urls: list[str]) -> list[str]:
        return list(
            self.db.scalars(select(RegistryEntry.id).where(RegistryEntry.url.in_(urls)))
        )

    def registry_ids_of(
        self,
        organization_id: str,
        project_id: str | None = None,
        app_id: str | None = None,
    ) -> set[str]:
        query = (
            select(App.registry_id)
            .join(Project, Project.id == App.project_id)
            .where(Project.organization_id == organization_id)
        )

        if project_id:
            query = query.where(App.project_id == project_id)

        if app_id:
            query = query.where(App.id == app_id)

        return set(self.db.scalars(query))

    def mark_synced(self, app: App) -> None:
        app.last_synced_at = now()
        self.db.flush()

    def create_project(
        self,
        organization_id: str,
        name: str,
        description: str = "",
        team_id: str | None = None,
    ) -> Project:
        name = name.strip()

        if not name:
            raise DirectoryError("name is required")

        project = Project(
            id=new_id(),
            organization_id=organization_id,
            name=name,
            slug=slugify(name),
            description=description.strip() or None,
            team_id=team_id,
            created_at=now(),
        )
        self.db.add(project)
        self.db.flush()

        return project

    def assign_project_team(
        self, organization_id: str, project_id: str, team_id: str | None
    ) -> None:
        project = self.project(organization_id, project_id)

        if project is None:
            raise DirectoryError("project not found")

        if team_id and self.team(organization_id, team_id) is None:
            raise DirectoryError("team not found")

        project.team_id = team_id or None
        self.db.flush()


class ProjectsWrites(ProjectsReads):
    def delete_project(self, organization_id: str, project_id: str) -> list[str]:
        project = self.project(organization_id, project_id)

        if project is None:
            raise DirectoryError("project not found")

        registry_ids = [a.registry_id for a in self.apps_of(project.id)]
        self.db.delete(project)
        self.db.flush()

        return registry_ids

    def create_app(
        self,
        project_id: str,
        registry_id: str,
        name: str,
        source_host_id: str | None,
    ) -> App:
        app = App(
            id=new_id(),
            project_id=project_id,
            registry_id=registry_id,
            name=name,
            source_host_id=source_host_id,
            created_at=now(),
        )
        self.db.add(app)
        self.db.flush()

        return app

    def delete_app(self, project_id: str, app_id: str) -> App | None:
        app = self.app(project_id, app_id)

        if app is None:
            return None

        self.db.delete(app)
        self.db.flush()

        return app

    def move_app(self, app: App, project: Project) -> None:
        app.project_id = project.id
        app.project = project
        self.db.flush()

    def set_app_host(self, app: App, source_host_id: str | None) -> None:
        app.source_host_id = source_host_id
        self.db.flush()

    def archive_project(self, project: Project, archived: bool) -> None:
        project.archived_at = (project.archived_at or now()) if archived else None
        self.db.flush()

    def archive_app(self, app: App, archived: bool) -> None:
        app.archived_at = (app.archived_at or now()) if archived else None
        self.db.flush()

    def set_app_ci(self, app: App, ci_host_id: str | None, job: str) -> None:
        app.ci_host_id = ci_host_id
        app.ci_job = job.strip()
        self.db.flush()

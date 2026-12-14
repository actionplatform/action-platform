"""The projects a caller sees — those their teams own, every one for an owner or admin — each with its team, the apps within reach, the caller's role and permissions on it, when it last moved and whether it is being torn down."""

from collections.abc import Callable

from action_platform.core.security.redact import without_credentials
from app.core.db.models import App, Project, Team
from app.repositories.pagination import paginate
from app.repositories.projects import (
    ArchivedFilter,
    ProjectsRepository,
    filter_projects,
    listed_apps,
)
from app.schemas import common, projects as schemas
from app.schemas.common import Page
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.jobs import JobQueue

CiKinds = Callable[[str, list[App]], dict[str, str]]


class ProjectView:
    def __init__(self, directory: ProjectsRepository, queue: JobQueue) -> None:
        self.directory = directory
        self.queue = queue

    def rows(
        self,
        caller: Caller,
        org: OrganizationRef,
        page: int | None = None,
        per: int = 10,
        kinds: CiKinds | None = None,
        archived: ArchivedFilter = "exclude",
    ) -> Page[schemas.ProjectRow]:
        """The organization's projects within the caller's reach; with `kinds`, each app carries its CI kind."""
        return self._listed(caller, [org], False, page, per, kinds, archived)

    def row(
        self, caller: Caller, org: OrganizationRef, project: Project
    ) -> schemas.ProjectRow:
        """One project the caller already reaches."""
        team = self.directory.team(org.id, project.team_id) if project.team_id else None
        apps = self.directory.apps_by_project([project.id], caller.app_id)

        listed = apps.get(project.id, [])

        return self._row(
            caller,
            None,
            project,
            team,
            listed,
            project.id in self.queue.projects_being_destroyed([org.id]),
            self.queue.apps_being_destroyed([org.id]),
            sources=self.directory.sources_of([a.registry_id for a in listed]),
        )

    def across(
        self,
        caller: Caller,
        page: int | None = None,
        per: int = 10,
        kinds: CiKinds | None = None,
        archived: ArchivedFilter = "exclude",
    ) -> Page[schemas.ProjectRow]:
        """Every project of every organization the caller belongs to, each row tagged with its organization."""
        return self._listed(
            caller,
            [o for o, _ in caller.organizations],
            True,
            page,
            per,
            kinds,
            archived,
        )

    def _listed(
        self,
        caller: Caller,
        orgs: list[OrganizationRef],
        tag: bool,
        page: int | None,
        per: int,
        kinds: CiKinds | None = None,
        archived: ArchivedFilter = "exclude",
    ) -> Page[schemas.ProjectRow]:
        ids = [o.id for o in orgs]
        found: Page[Project] = paginate(
            self.directory.db,
            filter_projects(
                self.directory.reachable(caller.project_reach(ids)), archived
            ),
            page,
            per,
        )
        by_org = {o.id: o for o in orgs}
        teams = self.directory.teams_in(ids)
        apps = self.directory.apps_by_project(
            [p.id for p in found.items], caller.app_id
        )
        tearing = self.queue.projects_being_destroyed(ids)
        tearing_apps = self.queue.apps_being_destroyed(ids)
        ci = self._kinds(kinds, found.items, apps)
        sources = self.directory.sources_of(
            [a.registry_id for listed in apps.values() for a in listed]
        )

        return found.map(
            lambda p: self._row(
                caller,
                by_org[p.organization_id] if tag else None,
                p,
                teams.get(p.team_id) if p.team_id else None,
                listed_apps(p, apps.get(p.id, []), archived),
                p.id in tearing,
                tearing_apps,
                ci,
                sources,
            )
        )

    @staticmethod
    def _kinds(
        kinds: CiKinds | None,
        projects: list[Project],
        apps: dict[str, list[App]],
    ) -> dict[str, str]:
        """The CI kind of each listed app by app id, asked once per organization."""
        if kinds is None:
            return {}

        found: dict[str, str] = {}

        for org_id in {p.organization_id for p in projects}:
            listed = [
                a
                for p in projects
                if p.organization_id == org_id
                for a in apps.get(p.id, [])
            ]
            found.update(kinds(org_id, listed))

        return found

    @staticmethod
    def _row(
        caller: Caller,
        org: OrganizationRef | None,
        project: Project,
        team: Team | None,
        apps: list[App],
        tearing_down: bool,
        tearing_apps: set[str],
        ci: dict[str, str] | None = None,
        sources: dict[str, tuple[str, str]] | None = None,
    ) -> schemas.ProjectRow:
        moments = [project.created_at] + [
            m for a in apps for m in (a.created_at, a.last_synced_at) if m
        ]

        return schemas.ProjectRow(
            id=project.id,
            name=project.name,
            slug=project.slug,
            description=project.description,
            archived_at=project.archived_at,
            team=common.Named(id=team.id, name=team.name) if team else None,
            apps=[
                schemas.AppInProject(
                    id=a.id,
                    name=a.name,
                    registry_id=a.registry_id,
                    source_host_id=a.source_host_id,
                    last_synced_at=a.last_synced_at,
                    tearing_down=a.id in tearing_apps,
                    archived_at=a.archived_at,
                    ci=(ci or {}).get(a.id),
                    url=ProjectView._url(sources, a),
                    default_branch=ProjectView._branch(sources, a),
                )
                for a in apps
            ],
            organization=common.Named(id=org.id, name=org.name) if org else None,
            created_at=project.created_at,
            updated_at=max(moments),
            tearing_down=tearing_down,
            role=caller.project_role(project),
            permissions=caller.project_permissions(project) or {},
        )

    @staticmethod
    def _url(sources: dict[str, tuple[str, str]] | None, app: App) -> str | None:
        url = (sources or {}).get(app.registry_id, ("", ""))[0]

        return without_credentials(url) if url else None

    @staticmethod
    def _branch(sources: dict[str, tuple[str, str]] | None, app: App) -> str | None:
        return (sources or {}).get(app.registry_id, ("", ""))[1] or None

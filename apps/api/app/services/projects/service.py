"""What happens to a project's apps: added from a repository, generated from a template, deleted with or without their repositories, kept in step with their host."""

from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.repository_identity import repository_key
from action_platform.core.security.origin import Origin
from app.core.db.database import within
from app.core.db.models import App, Project
from app.core.errors import Conflict, Invalid
from app.core.shared.urls import GitUrl
from app.modules.agents.services import SessionsService
from app.repositories.base import DEFAULT_GIT_AUTHOR
from app.repositories.projects import AppFootprint
from app.schemas import InitRequest, InstallSpec, SourceCredentials
from app.schemas.refs import OrganizationRef
from app.services.activity import ActivityService
from app.services.integrations.hosts import HostCredentials
from app.services.projects.apps import AppService
from app.services.projects.naming import check_app_url
from app.services.projects.organization_import.directory import ImportDirectory
from app.services.projects.removal import ProjectRemoval
from app.services.workspace.app_context import AppContext
from app.services.workspace.checkout import Workspaces
from app.services.workspace.git_auth import git_auth
from app.services.workspace.host import host_reader
from app.services.workspace.snapshot import SnapshotService

NO_MANIFEST = "this app can't be registered again without installing the platform on the repository"


class ProjectService:
    def __init__(self, writes: ImportDirectory, apps: AppService) -> None:
        self.writes = writes
        self.apps = apps
        self.activity = ActivityService(within(writes.db))
        self.context = AppContext(apps.registry, apps.configs)

    def knows_repository(self, organization_ids: list[str], repository: str) -> bool:
        """Whether `repository` (owner/name or a git URL, matched as the CLI matches a checkout's remote) is an app of one of `organization_ids`."""
        key = repository_key(repository)

        return bool(key) and any(
            repository_key(url) == key
            for url in self.writes.repository_urls_in(organization_ids)
        )

    def add_app(
        self,
        org: OrganizationRef,
        project: Project,
        url: str,
        install: InstallSpec | None,
    ) -> tuple[App, dict[str, Any]]:
        """Clone `url` into the registry, register it in `project`, import its activity."""
        url = url.strip()

        if not url:
            raise Invalid("url is required")

        check_app_url(url)

        host_id = self.writes.host_id_for_url(org.id, url)
        kind = GitUrl(url).kind

        if kind and host_id is None:
            raise Invalid(
                f"No {kind} host at {Origin.parse(url) or url} is connected to this organization. Connect one in Settings so private repositories can be cloned.",
            )

        credentials = HostCredentials(self.writes).for_url(
            org.id, url, with_author=True
        )
        entry = self.apps.add(url, None, credentials, install)
        existing = self.writes.app_by_registry_id(entry["id"])

        if existing is not None:
            app, owner = existing

            if owner.organization_id != org.id:
                raise Conflict(f"{entry['name']} is already on the platform")

            if owner.id != project.id:
                raise Conflict(
                    f"{entry['name']} is already an app of project {owner.name}"
                )

            return app, entry

        app = self.writes.create_app(project.id, entry["id"], entry["name"], host_id)
        self.activity.sync_all(
            app.id, self.writes.credentials_for(org.id, host_id), GitUrl(url).repo
        )

        return app, entry

    def init_app(
        self,
        org: OrganizationRef,
        project: Project,
        body: InitRequest,
        source_host_id: str | None,
        template_source: str | None,
    ) -> tuple[App, dict[str, Any]]:
        """Generate an app from a template with the organization's host and identity, push it, register it."""
        creds = (
            self.writes.credentials_for(org.id, source_host_id)
            if source_host_id
            else None
        )

        if body.push and creds is None:
            raise Invalid("pushing needs a source host")

        name, email = self.writes.git_author_of(org.id)
        request = body.model_copy(
            update={
                "author": body.author
                if body.author is not None
                else ("" if (name, email) == DEFAULT_GIT_AUTHOR else name),
                "credentials": SourceCredentials(
                    **{
                        **(creds.as_dict() if creds else {}),
                        "author_name": name,
                        "author_email": email,
                    }
                ),
                "source": self.writes.source_spec_by_name(org.id, template_source),
            }
        )
        result = self.apps.init(request)
        app = self.writes.create_app(
            project.id, result["id"], result["name"], source_host_id
        )

        if result.get("pushed") and creds is not None:
            self.activity.sync_all(app.id, creds, GitUrl(result.get("url", "")).repo)

        return app, result

    def delete(
        self, org: OrganizationRef, project: Project, repositories: bool
    ) -> tuple[list[str], list[str]]:
        """Remove the project and its apps from the platform; with `repositories`, delete their repositories on the host first."""
        return self._removal().project(org, project, repositories)

    def delete_app(
        self, org: OrganizationRef, project: Project, app: App, repository: bool
    ) -> tuple[list[str], list[str]]:
        return self._removal().app(org, project, app, repository)

    def archive_project(self, project: Project, archived: bool) -> None:
        """Archive the project, and every app inside it with it, or reactivate it; nothing it holds is removed."""
        self.writes.archive_project(project, archived)

    def archive_app(self, app: App, archived: bool) -> None:
        """Archive one app or reactivate it; nothing it holds is removed."""
        self.writes.archive_app(app, archived)

    def _removal(self) -> ProjectRemoval:
        return ProjectRemoval(within(self.writes.db), self.writes.sealer, self.apps)

    def removal(self, org: OrganizationRef, app: App) -> dict[str, Any]:
        """What removing `app` loses, and whether its repository has platform.toml: without one it cannot be added again until the platform is installed on it."""
        kept = AppFootprint(self.writes.db).of(app)
        sessions = SessionsService(self.writes.db).open_on(app.id)
        drafts = self.apps.registry.drafts
        manifest = self._has_manifest(org, app)
        lost = [
            label
            for label, there in (
                (f"{kept['scopes']} scopes", kept["scopes"]),
                (f"{kept['deployments']} deployments", kept["deployments"]),
                (f"{kept['readiness']} readiness checks", kept["readiness"]),
                (
                    f"vulnerability scans ({kept['vulnerabilities']} findings)",
                    kept["scanned"] or kept["vulnerabilities"],
                ),
                (f"{kept['jobs']} jobs and their logs", kept["jobs"]),
                ("the CI link", kept["ci_link"]),
                ("the code host", kept["code_host"]),
                ("the protection settings", kept["protection"]),
                ("the adoption state", kept["adoption"]),
                (
                    "pending edits",
                    drafts is not None and drafts.paths(app.registry_id),
                ),
            )
            if there
        ]

        return {
            "id": app.id,
            "registry_id": app.registry_id,
            "name": app.name,
            **kept,
            "open_sessions": sessions,
            "drafts": bool(drafts is not None and drafts.paths(app.registry_id)),
            "manifest": manifest,
            "lost": lost,
            "warnings": [
                *([NO_MANIFEST] if manifest is False else []),
                *_sessions_kept(sessions),
            ],
        }

    def _has_manifest(self, org: OrganizationRef, app: App) -> bool | None:
        """Whether the repository has platform.toml, read from the host, else from a checkout; None when neither can tell."""
        try:
            entry = self.apps.registry.get(app.registry_id)
        except ActionPlatformError:
            return None

        credentials = HostCredentials(self.writes).for_app(org.id, app)
        repo = GitUrl(entry.url).repo if entry.url else None
        reader = host_reader(credentials, repo) if repo else None

        try:
            if reader is not None and repo:
                return (
                    reader.file(repo, entry.default_branch or "main", CONFIG_FILE)
                    is not None
                )

            drafts = self.apps.registry.drafts

            if drafts is not None and CONFIG_FILE in drafts.paths(app.registry_id):
                return None

            with (
                git_auth(credentials),
                Workspaces(self.apps.registry).scratch(
                    app.registry_id, ensure=False
                ) as (
                    _,
                    root,
                ),
            ):
                return (root / CONFIG_FILE).exists()
        except ActionPlatformError:
            return None

    def sync_activity(self, org: OrganizationRef, app: App) -> dict[str, str | None]:
        """Import releases and pull requests again, attaching a host to the app when its url says which. The tags come from the app's snapshot, built from the host when it has none; a failure to read them is reported with the others."""
        self.writes.relink_app_host(org.id, app)
        creds = self.writes.for_app(org.id, app)
        tags: list[dict[str, Any]] | None = None

        with git_auth(SourceCredentials(**creds.as_dict()) if creds else None):
            try:
                tags = SnapshotService(self.apps.registry, self.apps.configs).releases(
                    app.registry_id
                )
                problem = None
            except ActionPlatformError as e:
                problem = str(e)

        errors = self.activity.sync_all(
            app.id, creds, self.context.repo_of(app), tags=tags
        )

        return {"tags": problem, **errors}


def _sessions_kept(count: int) -> list[str]:
    if not count:
        return []

    noun = "session" if count == 1 else "sessions"

    return [
        f"{count} open agent {noun} stay readable, recordable and closable after the removal, marked app_removed"
    ]

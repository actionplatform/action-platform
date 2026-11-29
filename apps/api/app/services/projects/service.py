"""What happens to a project's apps: added from a repository, generated from a template, deleted with or without their repositories, kept in step with their host."""

import contextlib
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.security.origin import Origin
from app.core.db.models import App, Organization, Project
from app.core.errors import Conflict, Invalid
from app.core.shared.urls import GitUrl
from app.repositories.base import DEFAULT_GIT_AUTHOR
from app.repositories.projects import AppFootprint
from app.schemas import InitRequest, InstallSpec, SourceCredentials
from app.services.access.enrich import credentials_for
from app.services.activity import ActivityService
from app.services.projects.apps import AppService
from app.services.projects.organization_import.directory import ImportDirectory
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
        self.activity = ActivityService(writes.db)
        self.context = AppContext(apps.registry, apps.configs)

    def add_app(
        self,
        org: Organization,
        project: Project,
        url: str,
        install: InstallSpec | None,
    ) -> tuple[App, dict[str, Any]]:
        """Clone `url` into the registry, register it in `project`, import its activity."""
        url = url.strip()

        if not url:
            raise Invalid("url is required")

        host_id = self.writes.host_id_for_url(org.id, url)
        kind = GitUrl(url).kind

        if kind and host_id is None:
            raise Invalid(
                f"No {kind} host at {Origin.parse(url) or url} is connected to this organization. Connect one in Settings so private repositories can be cloned.",
            )

        credentials = credentials_for(self.writes, org, None, {"url": url})
        entry = self.apps.add(url, None, SourceCredentials(**credentials), install)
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
        org: Organization,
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
        self, org: Organization, project: Project, repositories: bool
    ) -> tuple[list[str], list[str]]:
        """Remove the project and its apps from the platform; with `repositories`, delete their repositories on the host first."""
        project_apps = self.writes.apps_of(project.id)
        deleted = [
            repo
            for app in project_apps
            if repositories
            and (repo := self.apps.delete_through_host(self.writes, org.id, app))
        ]
        registry_ids = [a.registry_id for a in project_apps]

        for registry_id in registry_ids:
            self._forget(registry_id)

        self.writes.delete_project(org.id, project.id)

        return registry_ids, deleted

    def delete_app(
        self, org: Organization, project: Project, app: App, repository: bool
    ) -> tuple[list[str], list[str]]:
        deleted = (
            self.apps.delete_through_host(self.writes, org.id, app)
            if repository
            else None
        )
        self._forget(app.registry_id)
        self.writes.delete_app(project.id, app.id)

        return [app.registry_id], [deleted] if deleted else []

    def removal(self, org: Organization, app: App) -> dict[str, Any]:
        """What removing `app` loses, and whether its repository has platform.toml: without one it cannot be added again until the platform is installed on it."""
        kept = AppFootprint(self.writes.db).of(app)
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
            "drafts": bool(drafts is not None and drafts.paths(app.registry_id)),
            "manifest": manifest,
            "lost": lost,
            "warnings": [NO_MANIFEST] if manifest is False else [],
        }

    def _has_manifest(self, org: Organization, app: App) -> bool | None:
        """Whether the repository has platform.toml, read from the host, else from a checkout; None when neither can tell."""
        try:
            entry = self.apps.registry.get(app.registry_id)
        except ActionPlatformError:
            return None

        creds = self.writes.credentials_for(org.id, app.source_host_id)
        credentials = SourceCredentials(**creds.as_dict()) if creds else None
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

    def sync_activity(self, org: Organization, app: App) -> dict[str, str | None]:
        """Import releases and pull requests again, attaching a host to the app when its url says which. The tags come from the app's snapshot, built from the host when it has none; a failure to read them is reported with the others."""
        url = self.apps.registry.get(app.registry_id).url

        if app.source_host_id is None:
            host_id = self.writes.host_id_for_url(org.id, url)

            if host_id:
                self.writes.set_app_host(app, host_id)

        creds = self.writes.credentials_for(org.id, app.source_host_id)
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

    def _forget(self, registry_id: str) -> None:
        with contextlib.suppress(ActionPlatformError):
            self.apps.remove(registry_id)

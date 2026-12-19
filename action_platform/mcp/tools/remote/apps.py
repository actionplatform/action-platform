"""Apps inside projects: list, register, generate, remove, sync and inspect the platform's clone."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core import project_types
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import (
    AppId,
    OrgId,
    ProjectId,
    app_in_project,
    org_of,
    project_of,
)
from action_platform.mcp.tools.remote.pending import hide
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("apps", "list"), annotations=READ_ONLY)
    def list_apps(organization: OrgId = None) -> list[schemas.AppRow]:
        """Apps the platform manages — one git repository each: id, name, url, branch, version. A token that spans every organization lists them all unless `organization` narrows it."""
        return remote.apps(organization=organization)

    @tool(mcp, operation("apps", "add"), annotations=REACHES_OUT)
    def add_app(
        project: ProjectId,
        url: Annotated[str, Field(description="Git url; the platform clones it")],
        install_type: Annotated[
            str | None,
            Field(
                description=f"{project_types.names()}: install the platform (platform.toml, code quality, CI, hooks) when the repository has none"
            ),
        ] = None,
        install_ci: Annotated[
            str | None,
            Field(
                description="github, gitlab, jenkins, bitbucket, or none for no pipeline files; default the CI the repository already has, else the one of its remote"
            ),
        ] = None,
        install_language: Annotated[
            str | None,
            Field(
                description="With install_type: python, go, node, php, java, kotlin, rust, ruby, csharp, elixir, swift, scala, shell, or none for no quality config; default detected from the repository"
            ),
        ] = None,
    ) -> schemas.AppAdded:
        """Register a repository as an app inside a project on the platform.

        A repository without platform.toml is refused with code `needs_install`;
        call again with install_type to have the platform files added to the
        clone, then commit them with branches_commit (branch + pull request).
        The answer carries `registry_id`: the id the other app tools take,
        and after an install `report`: the CI chosen, the CIs found in the
        repository, warnings, and the stages to paste into a kept Jenkinsfile.
        Needs project.manage.

        A deploy starts only when the platform dispatches the target's workflow (`workflow_dispatch`, inputs `version` and `registry`) on an existing release tag; a workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release and breaks the rule.
        """
        install = {"type": install_type, "ci": install_ci} if install_type else None

        if install is not None and install_language:
            install["language"] = install_language

        row = project_of(remote, project)

        return remote.add_app(row.id, url, install, org_of(row))

    @tool(
        mcp,
        operation("apps", "remove"),
        annotations=DESTRUCTIVE,
    )
    def remove_app(
        id: AppId,
        repository: Annotated[
            bool,
            Field(
                description="Also delete the repository on the code host — irreversible; only with an explicit yes from the user"
            ),
        ] = False,
        dry_run: Annotated[
            bool,
            Field(
                description="true (default) lists what removing loses and warns when the repository has no platform.toml; false removes, only after the user's yes"
            ),
        ] = True,
    ) -> schemas.Removed | schemas.AppRemoval:
        """Remove an app from its project and drop the platform's clone. The repository on the code host stays unless `repository` is true.

        The dry run (default) lists what goes with the app: its scopes,
        deployments, readiness checks, vulnerability scans, jobs and logs, CI
        link, code host, protection and adoption state. `open_sessions` counts
        the app's open agent sessions: they stay readable, recordable and
        closable after the removal, marked `app_removed`. `warnings` says when the
        repository has no platform.toml: the app can't be registered again
        without installing the platform on the repository. To keep all of it
        while reorganizing, use apps_move instead.
        Needs project.manage.
        """
        project, app = app_in_project(remote, id)

        if dry_run:
            return remote.removal(project.id, app.id, org_of(project))

        return remote.remove_app(project.id, app.id, repository, org_of(project))

    @tool(mcp, operation("apps", "archive"), annotations=REACHES_OUT)
    def archive_app(
        id: AppId,
        archived: Annotated[
            bool, Field(description="true archives the app, false reactivates it")
        ] = True,
    ) -> schemas.AppRef:
        """Archive one app, or reactivate it (needs project.manage). Archived, it leaves insights, delivery, risk and readiness totals, security counts and scans, scheduled jobs and CI-driven actions; its history stays and projects_list shows it with archived=include or only."""
        project, app = app_in_project(remote, id, archived="include")

        return remote.archive_app(project.id, app.id, archived, org_of(project))

    @tool(mcp, operation("apps", "move"), annotations=REACHES_OUT)
    def move_app(
        project: Annotated[
            str,
            Field(
                description="Target project id or slug from projects_list, in the app's organization"
            ),
        ],
        id: Annotated[
            str | None, Field(description="App id from apps_list; or pass `ids`")
        ] = None,
        ids: Annotated[
            list[str] | None,
            Field(description="Several app ids from apps_list, moved all or none"),
        ] = None,
        dry_run: Annotated[
            bool,
            Field(
                description="true (default) shows what moves where; false moves, after the user's yes"
            ),
        ] = True,
    ) -> schemas.AppsMoved:
        """Move one app (`id`) or several (`ids`) into another project of the same organization without losing anything.

        Only the project changes: the app id, registry id, scopes, deployments,
        releases, readiness, jobs and logs, vulnerability scans, CI link, code
        host, protection, adoption state and pending edits stay. Nothing is
        cloned and platform.toml is not checked. Needs project.manage on the
        source and the target project; the move is recorded in the app's
        activity. Callers who do not see the target project lose sight of the app.
        """
        wanted = [*([id] if id else []), *(ids or [])]

        if not wanted:
            raise ActionPlatformError("pass `id` or `ids`: apps_list shows them")

        return remote.move_apps(wanted, project, dry_run)

    @tool(
        mcp,
        operation("projects", "delete"),
        annotations=DESTRUCTIVE,
    )
    def delete_project(
        project: ProjectId,
        repositories: Annotated[
            bool,
            Field(
                description="Also delete every app's repository on the code host — irreversible; only with an explicit yes from the user"
            ),
        ] = False,
    ) -> schemas.Removed:
        """Delete a project and remove its apps from the platform. Repositories on the code host stay unless `repositories` is true. Needs project.manage."""
        row = project_of(remote, project)

        return remote.delete_project(row.id, repositories, org_of(row))

    @tool(mcp, operation("apps", "sync"), annotations=REACHES_OUT)
    def sync_app(
        id: AppId,
        reset: Annotated[
            bool,
            Field(
                description="Drop the app's pending edits and read platform.toml again from the repository, deploy targets included, even when nothing changed on the host"
            ),
        ] = False,
    ) -> schemas.AppEntry | schemas.Pending:
        """git fetch + fast-forward the platform's clone. Run before auditing or releasing. It runs on the platform's worker and is followed until it ends; one still running after 15 minutes answers its `status`, and apps_get shows the clone once it is current. A repository renamed or transferred on the code host moves the app's url and source_host.repo to its current name, the app's id and history kept. Needs app.sync."""
        return hide(
            remote.sync_app(id, reset=reset),
            "apps_get shows the clone once it is current",
        )

    @tool(mcp, operation("apps", "get"), annotations=READ_ONLY)
    def app_info(id: AppId) -> schemas.AppDetail:
        """platform.toml as the platform keeps it, current branch, latest tag and whether the clone is clean; `omitted` names the tables of the repository's file this leaves out or holds differently (apps_manifest returns the file as it is)."""
        return remote.app(id)

    @tool(
        mcp,
        operation("apps", "prompt"),
        annotations=READ_ONLY,
    )
    def app_context_prompt(id: AppId) -> str:
        """The Markdown brief that readies any coding agent to work on the app: repository, default and integration branches, language, type and template, scopes with the version running in each, deploy targets, CI link, the platform's git-flow rules, open vulnerabilities (counts), the latest releases and deployments, and which tools to start with. Same data as the app overview; paste it into any agent terminal or follow it yourself."""
        project, app = app_in_project(remote, id)

        return remote.app_context_prompt(project.id, app.id, org_of(project))

    @tool(mcp, operation("apps", "init"), annotations=REACHES_OUT)
    def init_app(
        project: ProjectId,
        type: Annotated[
            str,
            Field(
                description=f"{project_types.names()}, or another type templates_list offers"
            ),
        ],
        name: Annotated[str, Field(description="Human name; the slug is derived")],
        stack: Annotated[
            str | None,
            Field(
                description="Stack of the template, such as python or node; templates_list shows them"
            ),
        ] = None,
        template: Annotated[
            str | None, Field(description="Template of the stack; omit for the default")
        ] = None,
        ci: Annotated[
            str, Field(description="github, gitlab, jenkins or bitbucket")
        ] = "github",
        cloud: Annotated[
            str | None,
            Field(
                description="Deploy overlay to apply, such as aws/lambda; omit for none"
            ),
        ] = None,
        source: Annotated[
            str | None,
            Field(
                description="Name of a custom template repository from templates_list; default official"
            ),
        ] = None,
        private: Annotated[
            bool,
            Field(
                description="false makes the repository public; only on the user's word"
            ),
        ] = True,
        license: Annotated[
            str,
            Field(description="mit, apache-2.0 or none (no LICENSE); ask the user"),
        ] = "none",
        owner: Annotated[
            str | None,
            Field(
                description="Account or organization on the code host that owns the new repository; default the host's default owner"
            ),
        ] = None,
        host: Annotated[
            str | None,
            Field(
                description="Code host id or name from list_hosts that creates the repository; default the organization's only host, the one whose default owner is `owner`, or the only one of the kind `ci` names"
            ),
        ] = None,
    ) -> schemas.Initialized:
        """Generate a new app inside a project from a template: the repository is created on the code host attached to the organization and pushed right away — confirm with the user first. A deploy starts only when the platform dispatches the target's workflow (`workflow_dispatch`, inputs `version` and `registry`) on an existing release tag; a workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release and breaks the rule. Needs project.manage."""
        row = project_of(remote, project)
        source_host = source_host_of(remote, row, host, owner, ci)

        return remote.init(
            row.id,
            {
                "source_host_id": source_host,
                "type": type,
                "stack": stack,
                "template": template,
                "name": name,
                "ci": ci,
                "cloud": cloud,
                "template_source": source,
                "github_owner": owner,
                "push": True,
                "private": private,
                "license": license,
            },
            org_of(row),
        )


def source_host_of(
    remote: Remote,
    project: schemas.ProjectRow,
    host: str | None,
    owner: str | None,
    ci: str | None = None,
) -> str:
    hosts = remote.hosts(organization=org_of(project))

    if host:
        match = [h for h in hosts if host in (h.id, h.name)]
    elif len(hosts) == 1:
        match = hosts
    else:
        match = [h for h in hosts if owner and h.default_owner == owner] or [
            h for h in hosts if ci and h.kind == ci
        ]

    if len(match) != 1:
        names = ", ".join(f"{h.name} ({h.id})" for h in hosts) or "none"
        raise ActionPlatformError(
            f"pick the code host that creates the repository with `host`: {names}"
        )

    return match[0].id

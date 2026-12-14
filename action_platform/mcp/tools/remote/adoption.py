"""Bring what already exists onto the platform: a GitHub organization's, GitLab group's or Bitbucket workspace's repositories, teams and people, and the code host each app reads from."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from action_platform.core import project_types
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import (
    AppId,
    OrgId,
    ProjectId,
    app_in_project,
    org_of,
    project_of,
)
from action_platform.mcp.tools.remote.pending import followed, outcome
from action_platform.remote.client import Remote

HostId = Annotated[
    str, Field(description="A GitHub, GitLab or Bitbucket host id from list_hosts")
]
Login = Annotated[
    str,
    Field(
        description="The organization, group (its full path) or workspace login, from organizations_candidates"
    ),
]


InstallType = Annotated[
    str, Field(description=f"Project type: {project_types.names()}")
]
InstallCi = Annotated[
    str,
    Field(description="CI files to add: github, gitlab, bitbucket, jenkins or none"),
]


class AppOverride(BaseModel):
    type: InstallType | None = None
    language: str | None = None
    ci: InstallCi | None = None


def install_apps(
    row: schemas.ProjectRow,
    apps: list[str] | None,
    overrides: dict[str, AppOverride] | None,
) -> list[str | dict[str, str]]:
    """The install request's apps: platform app ids, each with its overrides; every app of the project when overrides name some and `apps` none."""
    known = {key: app.id for app in row.apps for key in (app.id, app.registry_id)}
    named = list(apps or (overrides and [a.id for a in row.apps]) or [])
    unknown = [a for a in [*named, *(overrides or {})] if a not in known]

    if unknown:
        raise ActionPlatformError(
            f"not an app of project {row.slug or row.id}: {', '.join(unknown)} (apps_list shows them)"
        )

    by_id = {
        known[key]: value.model_dump(exclude_none=True)
        for key, value in (overrides or {}).items()
    }
    out: list[str | dict[str, str]] = []

    for key in dict.fromkeys(known[a] for a in named):
        fields = by_id.get(key)
        out.append({"app_id": key, **fields} if fields else key)

    return out


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def list_hosts(organization: OrgId = None) -> list[schemas.HostRow]:
        """Code hosts connected to the organization (GitHub, GitLab, Bitbucket): id, kind, account and how it is authorised — never the token."""
        return remote.hosts(organization)

    @tool(mcp, annotations=REACHES_OUT)
    def set_app_host(
        id: AppId,
        host: Annotated[
            str | None,
            Field(
                description="Code host id from list_hosts; null clears it, and the clone goes without credentials (public repositories only)"
            ),
        ] = None,
    ) -> schemas.AppHost:
        """Choose which connected code host, and so which token, the app's clone, pushes and pull requests use (needs project.manage) — the fix when a private repository answers 401."""
        project, app = app_in_project(remote, id)

        return remote.set_app_host(project.id, app.id, host, org_of(project))

    @tool(
        mcp,
        operation("apps", "adopt"),
        aliases=("adoption_prompt",),
        annotations=READ_ONLY,
    )
    def adoption_prompt(
        id: AppId,
        job: Annotated[
            str | None,
            Field(
                description="Id of a finished install dry run of the project; default the newest"
            ),
        ] = None,
    ) -> str:
        """The Markdown brief that makes any coding agent review one app's install plan and install the platform locally with the CLI: files created and kept, warnings, the `action-platform install` command with the plan's own options, and how to bring it back through git-flow (needs project.manage). The plan is the one a project install dry run computed (projects_preview, or the project's adoption page); without one the call is refused and says how to start it."""
        project, app = app_in_project(remote, id)

        return remote.adoption_prompt(project.id, app.id, job, org_of(project))

    @tool(
        mcp,
        operation("projects", "preview"),
        aliases=("preview_install",),
        annotations=REACHES_OUT,
    )
    def preview_install(
        project: ProjectId,
        apps: Annotated[
            list[str] | None,
            Field(
                description="App ids from apps_list; default every app of the project"
            ),
        ] = None,
        type: Annotated[
            str | None,
            Field(
                description=f"Project type: {project_types.names()}; default web for an app without platform.toml"
            ),
        ] = None,
        ci: Annotated[
            str | None,
            Field(
                description="CI files to add: github, gitlab, bitbucket, jenkins or none; default what the repository already uses"
            ),
        ] = None,
        language: Annotated[
            str | None, Field(description="Default: detected from the repository")
        ] = None,
        overrides: Annotated[
            dict[str, AppOverride] | None,
            Field(
                description="Per app id: the type, language or ci that app takes instead of the run's"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.ProjectInstallPlan | schemas.Pending:
        """Run the project's install dry run (needs project.manage): on the worker, each app's repository is cloned fresh and the installer computes its plan — the files it would create and keep, the warnings, the CI, the starting version — without writing anything. An app that already has platform.toml reads as `installed` with the type, language and ci it declares (`settings`), unless a type, language or ci passed here or in `overrides` differs from them: then it reads as `update`, and its plan lists each change (`changes`, field from → to) and the CI and quality files the new settings add. It waits for the run and answers its plan, as projects_plan does; one still running after 15 minutes answers its `status`, and projects_plan shows the plan once it ends. The brief to install an app locally is apps_adopt."""
        row = project_of(remote, project, organization)
        chosen = {"type": type, "ci": ci, "language": language}

        queued = remote.preview_install(
            row.id,
            {
                "apps": install_apps(row, apps, overrides),
                **{k: v for k, v in chosen.items() if v is not None},
            },
            organization or org_of(row),
        )
        done = followed(remote, [queued.job], "projects_plan shows the plan")

        if isinstance(done, schemas.Pending):
            return done

        return remote.install_plan(row.id, queued.job, organization or org_of(row))

    @tool(
        mcp,
        operation("projects", "plan"),
        aliases=("install_plan",),
        annotations=READ_ONLY,
    )
    def install_plan(
        project: ProjectId,
        job: Annotated[
            str | None,
            Field(
                description="Id of a finished install dry run of the project; default the newest"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.ProjectInstallPlan:
        """The plan of a finished install dry run of the project (needs project.manage), the newest unless `job` names one: per app its state (`missing`, `installed`, `update`, `pr_open`, `failed`) and reason, the settings an installed app's platform.toml declares and, when it can be installed or updated, the plan — type, language, ci, detected CI, files created and kept, warnings, version and its source, base and branch, and for `update` the changed settings. Refused until a dry run finished: projects_preview starts one."""
        row = project_of(remote, project, organization)

        return remote.install_plan(row.id, job, organization or org_of(row))

    @tool(
        mcp,
        operation("apps", "suggest"),
        aliases=("suggest_adoption",),
        annotations=REACHES_OUT,
    )
    def suggest_adoption(
        id: AppId,
        job: Annotated[
            str | None,
            Field(
                description="Id of a suggestion job this tool started; without it a new one starts"
            ),
        ] = None,
    ) -> schemas.AiTaskStarted | schemas.AiTaskJob:
        """Ask the organization's AI provider (Settings, AI; refused while it is off) to read the app's existing CI (Jenkinsfile, .gitlab-ci.yml, .github/workflows, bitbucket-pipelines.yml), build manifests and platform.toml through the code host and propose its install settings (needs project.manage). Without `job` it starts the suggestion and answers its `job_id`; call again with `job` to read the proposal. The proposal has type, language and ci (each with why, confidence and the files it cites), deploy targets, build commands and how each existing CI job maps to the platform's checks or stays as it is; `dropped` lists what the platform's check refused and why. Nothing is applied: show it to the user, and pass the type, language and ci they accept to projects_preview as `overrides`."""
        project, app = app_in_project(remote, id)

        if job:
            return remote.ai_task_job(project.id, app.id, job, org_of(project))

        return remote.start_ai_task(project.id, app.id, "adoption", {}, org_of(project))

    @tool(
        mcp,
        operation("organizations", "candidates"),
        aliases=("list_import_organizations",),
        annotations=READ_ONLY,
    )
    def list_import_organizations(
        host: HostId, organization: OrgId = None
    ) -> schemas.ImportOrganizations:
        """The organizations (GitHub), top-level groups (GitLab) or workspaces (Bitbucket) and the account the code host can read (needs org.manage). On GitHub, `install_url` installs the GitHub App on another organization when one is missing."""
        return remote.import_organizations(host, organization)

    @tool(
        mcp,
        operation("organizations", "preview"),
        aliases=("preview_organization_import",),
        annotations=READ_ONLY,
    )
    def preview_organization_import(
        host: HostId, login: Login, organization: OrgId = None
    ) -> schemas.ImportPreview:
        """What importing would bring (needs org.manage): its repositories (imported_as when already an app), projects (GitHub Projects, GitLab subgroups, Bitbucket projects), teams (GitHub teams, GitLab subgroups; exists when already a team) and people with their host role (org_admin, team_maintainer, member) and a status — member, user (has an account), invited, invitable (by email), invitable_login (invited by login, verified when they accept), or no_email (no email and no OAuth app for the host to verify a login). `limits` says what the host cannot provide. Show it and let the user pick before organizations_import."""
        return remote.import_preview(host, login, organization)

    @tool(
        mcp,
        operation("organizations", "import"),
        aliases=("import_organization",),
        annotations=REACHES_OUT,
    )
    def import_organization(
        host: HostId,
        login: Login,
        repositories: Annotated[
            list[str],
            Field(description="full_name of each repository to bring in as an app"),
        ],
        teams: Annotated[
            list[str] | None, Field(description="Team slugs to recreate")
        ] = None,
        people: Annotated[
            list[str] | None,
            Field(
                description="Logins to invite; emailed when the platform has SMTP, members_invitations_list has the links"
            ),
        ] = None,
        role: Annotated[
            Literal["admin", "deployer", "developer", "viewer"],
            Field(
                description="Platform role of the people imported by default: admin, deployer, developer or viewer"
            ),
        ] = "developer",
        roles: Annotated[
            dict[str, Literal["admin", "deployer", "developer", "viewer"]] | None,
            Field(
                description="Platform role per host role (org_admin, team_maintainer, member); a host role left out gets `role`"
            ),
        ] = None,
        people_roles: Annotated[
            dict[str, Literal["admin", "deployer", "developer", "viewer"]] | None,
            Field(description="Platform role per login, over `roles`"),
        ] = None,
        project: Annotated[
            str | None,
            Field(
                description="Project id from projects_list for the repositories no host project places; default a project of their own each"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> dict[str, Any] | schemas.Pending:
        """Import the picked repositories, teams and people of a GitHub organization, GitLab group or Bitbucket workspace (needs org.manage and an admin-scoped token). It waits for the import and answers what it did: the projects, apps, teams, members, invitations by email and by login, the teams waiting for each invitee, and what was skipped; one still running after 15 minutes answers its `status`, and apps_list shows the apps as they arrive. Show the preview and ask first."""
        queued = remote.import_organization(
            {
                "host_id": host,
                "organization": login,
                "repositories": repositories,
                "teams": teams or [],
                "people": people or [],
                "role": role,
                "roles": roles or {},
                "people_roles": people_roles or {},
                "project_id": project,
            },
            organization,
        )
        done = followed(remote, [queued.job], "apps_list shows the apps as they arrive")

        if isinstance(done, schemas.Pending):
            return done

        return outcome(done)

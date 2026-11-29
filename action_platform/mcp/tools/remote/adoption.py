"""Bring what already exists onto the platform: a GitHub organization's, GitLab group's or Bitbucket workspace's repositories, teams and people, and the code host each app reads from."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, OrgId, app_in_project, org_of
from action_platform.remote.client import Remote

HostId = Annotated[
    str, Field(description="A GitHub, GitLab or Bitbucket host id from list_hosts")
]
Login = Annotated[
    str,
    Field(
        description="The organization, group (its full path) or workspace login, from list_import_organizations"
    ),
]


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
        """Choose which connected code host, and so which token, the app's clone, pushes and pull requests use (needs app.flow) — the fix when a private repository answers 401."""
        project, app = app_in_project(remote, id)

        return remote.set_app_host(project.id, app.id, host, org_of(project))

    @tool(mcp, annotations=READ_ONLY)
    def adoption_prompt(
        id: AppId,
        job: Annotated[
            str | None,
            Field(
                description="Id of a finished install dry run of the project; default the newest"
            ),
        ] = None,
    ) -> str:
        """The Markdown brief that makes any coding agent review one app's install plan and install the platform locally with the CLI: files created and kept, warnings, the `action-platform install` command with the plan's own options, and how to bring it back through git-flow (needs project.manage). The plan is the one the project's adoption page computed with a dry run; without one the call is refused and says to run it there first."""
        project, app = app_in_project(remote, id)

        return remote.adoption_prompt(project.id, app.id, job, org_of(project))

    @tool(mcp, annotations=READ_ONLY)
    def list_import_organizations(
        host: HostId, organization: OrgId = None
    ) -> schemas.ImportOrganizations:
        """The organizations (GitHub), top-level groups (GitLab) or workspaces (Bitbucket) and the account the code host can read (needs org.manage). On GitHub, `install_url` installs the GitHub App on another organization when one is missing."""
        return remote.import_organizations(host, organization)

    @tool(mcp, annotations=READ_ONLY)
    def preview_organization_import(
        host: HostId, login: Login, organization: OrgId = None
    ) -> schemas.ImportPreview:
        """What importing would bring (needs org.manage): its repositories (imported_as when already an app), projects (GitHub Projects, GitLab subgroups, Bitbucket projects), teams (GitHub teams, GitLab subgroups; exists when already a team) and people with their host role (org_admin, team_maintainer, member) and a status — member, user (has an account), invited, invitable (by email), invitable_login (invited by login, verified when they accept), or no_email (no email and no OAuth app for the host to verify a login). `limits` says what the host cannot provide. Show it and let the user pick before import_organization."""
        return remote.import_preview(host, login, organization)

    @tool(mcp, annotations=REACHES_OUT)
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
                description="Logins to invite; emailed when the platform has SMTP, list_invitations has the links"
            ),
        ] = None,
        role: Literal["admin", "deployer", "developer", "viewer"] = "developer",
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
                description="Project id from list_projects for the repositories no host project places; default a project of their own each"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.JobQueued:
        """Import the picked repositories, teams and people of a GitHub organization, GitLab group or Bitbucket workspace (needs org.manage and an admin-scoped token). Runs as a job: the answer is its id — follow it with job_status, whose result lists the projects, apps, teams, members, invitations by email and by login, the teams waiting for each invitee, and what was skipped. Show the preview and ask first."""
        return remote.import_organization(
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

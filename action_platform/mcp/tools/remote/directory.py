"""Who the token acts as, and the organization around it: organizations, projects, teams, members and invitations."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform import __version__
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import (
    OrgId,
    ProjectId,
    org_of,
    project_of,
)
from action_platform.mcp.tools.remote.since import outdated
from action_platform.remote.catalog import archived_query
from action_platform.remote.client import Remote

OrgRole = Literal["owner", "admin", "member"]
TeamRole = Literal["maintainer", "deployer", "developer", "viewer"]
UserId = Annotated[str, Field(description="User id from members_list")]


def register(mcp: Any, remote: Remote) -> None:
    def invitation(row: schemas.InvitationRow) -> schemas.Invitation:
        return schemas.Invitation(
            **row.model_dump(), link=f"{remote.server}/invite/{row.id}"
        )

    @tool(
        mcp,
        operation("organizations", "whoami"),
        annotations=READ_ONLY,
    )
    def whoami() -> schemas.WhoAmI:
        """Who these tools act as and what they may do: account, organization, organization role (owner, admin or member), `teams` with the role in each (maintainer, deployer, developer or viewer; a member's permissions on a project come from their role in the team that owns it), the token's scope and reach (project/app), and the permissions that result — call first when unsure whether an action is allowed. `client_version` is this MCP server's library version and `min_client_version` the lowest one whose tools cover what the platform's briefs name; `upgrade` says how to update when this server is older."""
        who = remote.whoami()

        return {
            "server": remote.server,
            "user": who.user,
            "organization": who.organization,
            "organizations": who.organizations,
            "spans_every_organization": who.organization is None,
            "role": who.role_name,
            "teams": [t.model_dump() for t in who.teams],
            "scope": who.scope,
            "limited_to": {"project": who.project, "app": who.app},
            "can": dict(who.permissions),
            "client_version": __version__,
            "min_client_version": who.min_client_version,
            "upgrade": outdated(who.min_client_version),
        }

    @tool(
        mcp,
        operation("organizations", "list"),
        annotations=READ_ONLY,
    )
    def list_organizations() -> list[schemas.OrganizationRow]:
        """Every organization the account belongs to, with the role there, the teams with the role in each, and what a token could be granted. The current token acts on one organization only (see whoami)."""
        return remote.organizations()

    @tool(
        mcp,
        operation("projects", "list"),
        annotations=READ_ONLY,
    )
    def list_projects(
        organization: OrgId = None,
        archived: Annotated[
            schemas.ArchivedFilter,
            Field(
                description="exclude leaves archived projects and apps out, include lists them with archived_at, only lists just them"
            ),
        ] = "exclude",
    ) -> list[schemas.ProjectRow]:
        """Projects with their team and apps; only the projects the account reaches (an admin sees every one, a member those of their teams); limited to the token's project or app when it has one. A token that spans every organization lists them all (each with its organization) unless `organization` narrows it. Archived projects and apps carry `archived_at` and are left out unless `archived` asks for them."""
        return remote.projects(organization=organization, **archived_query(archived))

    @tool(
        mcp,
        operation("projects", "prompt"),
        annotations=READ_ONLY,
    )
    def project_context_prompt(project: ProjectId, organization: OrgId = None) -> str:
        """The Markdown brief to start work on a project: every app in your reach with its type, stack and repository, how they relate (shared deploy targets and scopes), what runs where (scope, app, version), open vulnerabilities per app, recent activity, the platform's git-flow rules and which tools to start with. Same data as the project's Copy prompt; paste it into any agent terminal or follow it yourself."""
        row = project_of(remote, project, organization)

        return remote.project_context_prompt(row.id, org_of(row))

    @tool(mcp, operation("teams", "list"), annotations=READ_ONLY)
    def list_teams(organization: OrgId = None) -> list[schemas.TeamRow]:
        """Teams in the organization: each member with their team role, and the projects each team owns that the account reaches."""
        return remote.teams(organization=organization)

    @tool(
        mcp,
        operation("members", "list"),
        annotations=READ_ONLY,
    )
    def list_members(organization: OrgId = None) -> list[schemas.MemberRow]:
        """Members of the organization: organization role (owner, admin or member) and, for each team, the team role."""
        return remote.members(organization=organization)

    @tool(
        mcp,
        operation("projects", "create"),
        annotations=REACHES_OUT,
    )
    def create_project(
        name: Annotated[str, Field(description="Project name")],
        description: Annotated[str, Field(description="Optional description")] = "",
        team_id: Annotated[
            str | None,
            Field(
                description="Team that owns the project, from teams_list. Required for a maintainer (of that team); an owner or admin may pick any team or leave it out"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Created:
        """Create a project owned by a team (needs project.manage and an admin-scoped token): an owner or admin picks any team or none, a maintainer only a team they maintain."""
        return remote.create_project(
            name, description, organization=organization, team_id=team_id
        )

    @tool(
        mcp,
        operation("teams", "create"),
        annotations=REACHES_OUT,
    )
    def create_team(
        name: Annotated[str, Field(description="Team name")],
        description: Annotated[str, Field(description="Optional description")] = "",
        organization: OrgId = None,
    ) -> schemas.Created:
        """Create a team in the organization (needs org.manage and an admin-scoped token)."""
        return remote.create_team(name, description, organization=organization)

    @tool(
        mcp,
        operation("teams", "update"),
        annotations=REACHES_OUT,
    )
    def update_team(
        team_id: Annotated[str, Field(description="Team id from teams_list")],
        name: Annotated[
            str | None, Field(description="New team name; omit to keep it")
        ] = None,
        description: Annotated[
            str | None, Field(description="New description; omit to keep it")
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Created:
        """Rename a team or change its description (needs org.manage and an admin-scoped token); an argument left out stays as it is. The change shows in the organization's audit trail."""
        current = next(
            (
                row
                for row in remote.teams(organization=organization)
                if row.id == team_id
            ),
            None,
        )

        if current is None:
            raise ActionPlatformError(f"no team {team_id!r}: teams_list shows them")

        return remote.update_team(
            team_id,
            current.name if name is None else name,
            (current.description or "") if description is None else description,
            organization=organization,
        )

    @tool(
        mcp,
        operation("teams", "delete"),
        annotations=DESTRUCTIVE,
    )
    def delete_team(
        team_id: Annotated[str, Field(description="Team id from teams_list")],
        organization: OrgId = None,
    ) -> schemas.Ok:
        """Delete a team (needs org.manage and an admin-scoped token). Refused while the team still owns projects: the refusal names them, and projects_assign moves each to another team first. Its members stay in the organization. Ask first; the change shows in the organization's audit trail."""
        remote.delete_team(team_id, organization=organization)

        return schemas.Ok()

    @tool(
        mcp,
        operation("members", "add", "teams"),
        annotations=REACHES_OUT,
    )
    def add_team_member(
        team_id: Annotated[str, Field(description="Team id from teams_list")],
        user_id: Annotated[str, Field(description="User id from members_list")],
        role: Annotated[
            TeamRole, Field(description="Their role in the team")
        ] = "developer",
        organization: OrgId = None,
    ) -> schemas.Ok | schemas.ApprovalHeld:
        """Put an organization member on a team with a team role (needs team.manage: an owner, an admin or a maintainer of that team, and an admin-scoped token). A member already on the team takes the new role. When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        return remote.add_team_member(team_id, user_id, role, organization=organization)

    @tool(
        mcp,
        operation("members", "update", "teams"),
        annotations=REACHES_OUT,
    )
    def set_team_member_role(
        team_id: Annotated[str, Field(description="Team id from teams_list")],
        user_id: UserId,
        role: Annotated[TeamRole, Field(description="Their new role in the team")],
        organization: OrgId = None,
    ) -> schemas.Ok | schemas.ApprovalHeld:
        """Change a member's role in a team: maintainer, deployer, developer or viewer (needs team.manage: an owner, an admin or a maintainer of that team, and an admin-scoped token). When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        return remote.set_team_member_role(
            team_id, user_id, role, organization=organization
        )

    @tool(
        mcp,
        operation("projects", "assign"),
        annotations=REACHES_OUT,
    )
    def assign_project_team(
        project_id: Annotated[str, Field(description="Project id from projects_list")],
        team_id: Annotated[
            str | None, Field(description="Team id from teams_list; null unassigns")
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Ok | schemas.ApprovalHeld:
        """Give a project to a team, or take it away with team_id=null (needs project.manage). When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        return remote.assign_project_team(
            project_id, team_id, organization=organization
        )

    @tool(mcp, operation("projects", "archive"), annotations=REACHES_OUT)
    def archive_project(
        project: ProjectId,
        archived: Annotated[
            bool, Field(description="true archives the project, false reactivates it")
        ] = True,
    ) -> schemas.ProjectRow:
        """Archive a project with every app inside it, or reactivate it (needs project.manage). Archived, it leaves insights, delivery, risk and readiness totals, security counts and scans, scheduled jobs and CI-driven actions; its history stays and projects_list shows it with archived=include or only."""
        row = project_of(remote, project, archived="include")

        return remote.archive_project(row.id, archived, org_of(row))

    @tool(
        mcp,
        operation("members", "role"),
        annotations=REACHES_OUT,
    )
    def set_member_role(
        user_id: Annotated[str, Field(description="User id from members_list")],
        role: Annotated[OrgRole, Field(description="owner, admin or member")],
        organization: OrgId = None,
    ) -> schemas.Ok:
        """Change a member's organization role: owner, admin or member (needs org.manage; only an owner gives or takes owner; the last owner cannot be demoted). A team role is set with teams_members_update."""
        return remote.set_member_role(user_id, role, organization=organization)

    @tool(
        mcp,
        operation("members", "remove"),
        annotations=DESTRUCTIVE,
    )
    def remove_member(user_id: UserId, organization: OrgId = None) -> schemas.Ok:
        """Remove a person from the organization: they lose every project and team here; their account stays. Needs org.manage; only an owner removes an owner. Ask first."""
        remote.remove_member(user_id, organization=organization)

        return schemas.Ok()

    @tool(
        mcp,
        operation("organizations", "leave"),
        annotations=DESTRUCTIVE,
    )
    def leave_organization(organization: OrgId = None) -> schemas.Ok:
        """Take the person this token acts as out of the organization: they lose every project and team here, and their tokens stop reaching it; their account stays. The last owner cannot leave; a read-only token or one limited to a project or app cannot either. Ask first."""
        remote.leave_organization(organization=organization)

        return schemas.Ok()

    @tool(
        mcp,
        operation("members", "remove", "teams"),
        annotations=DESTRUCTIVE,
    )
    def remove_team_member(
        team_id: Annotated[str, Field(description="Team id from teams_list")],
        user_id: UserId,
        organization: OrgId = None,
    ) -> schemas.Ok | schemas.ApprovalHeld:
        """Take a member off a team; they stay in the organization and lose the team's projects (needs team.manage: an owner, an admin or a maintainer of that team). When the approval policy holds it, nothing changes yet: the answer is `approval` and `message` (waiting for approval: <id>), and it happens once the people the policy names approve it (deployments_approvals, deployments_decide)."""
        held = remote.remove_team_member(team_id, user_id, organization=organization)

        return held or schemas.Ok()

    @tool(
        mcp,
        operation("invitations", "list", "members"),
        annotations=READ_ONLY,
    )
    def list_invitations(organization: OrgId = None) -> list[schemas.Invitation]:
        """Pending invitations into the organization: email, or the code-host login for one an import made without an email, organization role, the teams joined on accepting (`team_roles` with the role in each), who invited, when it expires and the link that accepts it (needs org.manage)."""
        return [invitation(row) for row in remote.invitations(organization)]

    @tool(
        mcp,
        operation("invitations", "create", "members"),
        annotations=REACHES_OUT,
    )
    def invite_member(
        email: Annotated[str, Field(description="The person's email")],
        role: Annotated[
            OrgRole, Field(description="Organization role: owner, admin or member")
        ] = "member",
        teams: Annotated[
            list[schemas.TeamSeat] | None,
            Field(
                description="Teams joined on accepting, each with a role. A member needs at least one; an owner or admin may have none"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Invitation:
        """Invite a person into the organization (needs org.manage; only an owner invites an owner). A `member` joins the teams listed in `teams`, each with a role (maintainer, deployer, developer or viewer), and sees only those teams' projects. The platform emails `link` when it has SMTP; otherwise hand it to them. There they sign in or sign up with that email to join. Inviting the same email again answers with the pending invitation."""
        seats = [seat.model_dump() for seat in teams or []]

        return invitation(remote.invite(email, role, organization, seats))

    @tool(
        mcp,
        operation("invitations", "delete", "members"),
        annotations=DESTRUCTIVE,
    )
    def cancel_invitation(
        id: Annotated[
            str, Field(description="Invitation id from members_invitations_list")
        ],
        organization: OrgId = None,
    ) -> schemas.Ok:
        """Cancel a pending invitation; its link stops working (needs org.manage)."""
        remote.cancel_invitation(id, organization)

        return schemas.Ok()

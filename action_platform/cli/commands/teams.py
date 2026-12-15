"""`action-platform teams …` — the organization's teams on the hosted platform: list, create, update, delete and who is on them."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote
from action_platform.remote.schemas import ApprovalHeld, TeamRow

app = typer.Typer(
    help="The organization's teams on the platform: list, create, update and delete them, and manage who is on each.",
    no_args_is_help=True,
)
members = typer.Typer(
    help="Who is on a team and their team role.", no_args_is_help=True
)
console = Console()

ROLES = "maintainer, deployer, developer or viewer"
TEAM = typer.Argument(..., help="Team id, slug or name from `teams list`")
USER = typer.Argument(..., help="User id from the organization's members")
ORGANIZATION = typer.Option(
    None,
    "--organization",
    help="Organization id or slug, for a token that spans every one",
)


def _team(remote: Remote, wanted: str, organization: str | None) -> TeamRow:
    for row in remote.teams(organization=organization):
        if wanted in (row.id, row.slug, row.name):
            return row

    raise ActionPlatformError(f"no team {wanted!r}: `action-platform teams list`")


def _held(answer: object) -> bool:
    if isinstance(answer, ApprovalHeld):
        console.print(escape(answer.message))

        return True

    return False


@app.command("list")
def list_teams(organization: str | None = ORGANIZATION) -> None:
    """Teams with their members and the projects they own."""
    for row in Remote.from_credentials().teams(organization=organization):
        projects = ", ".join(p.name for p in row.projects) or "-"
        console.print(
            f"{escape(row.name)} ({row.id}): {len(row.members)} members; projects: {escape(projects)}"
        )


@app.command("create")
def create(
    name: str = typer.Argument(..., help="Team name"),
    description: str = typer.Option("", "--description", help="Optional description"),
    organization: str | None = ORGANIZATION,
) -> None:
    """Create a team (needs org.manage)."""
    row = Remote.from_credentials().create_team(
        name, description, organization=organization
    )
    console.print(f"{escape(row.name)} created ({row.id})")


@app.command("update")
def update(
    team: str = TEAM,
    name: str | None = typer.Option(None, "--name", help="New team name"),
    description: str | None = typer.Option(
        None, "--description", help="New description"
    ),
    organization: str | None = ORGANIZATION,
) -> None:
    """Rename a team or change its description; what is left out stays as it is."""
    remote = Remote.from_credentials()
    current = _team(remote, team, organization)
    row = remote.update_team(
        current.id,
        current.name if name is None else name,
        (current.description or "") if description is None else description,
        organization=organization,
    )
    console.print(f"{escape(row.name)} updated")


@app.command("delete")
def delete(
    team: str = TEAM,
    organization: str | None = ORGANIZATION,
) -> None:
    """Delete a team. Refused while it owns projects; the refusal names them."""
    remote = Remote.from_credentials()
    current = _team(remote, team, organization)
    remote.delete_team(current.id, organization=organization)
    console.print(f"{escape(current.name)} deleted")


@members.command("add")
def add(
    team: str = TEAM,
    user: str = USER,
    role: str = typer.Option("developer", "--role", help=f"Team role: {ROLES}"),
    organization: str | None = ORGANIZATION,
) -> None:
    """Put a member on a team with a team role; one already on it takes the new role."""
    remote = Remote.from_credentials()
    current = _team(remote, team, organization)
    answer = remote.add_team_member(current.id, user, role, organization=organization)

    if not _held(answer):
        console.print(f"{escape(user)} is on {escape(current.name)} as {role}")


@members.command("update")
def update_member(
    team: str = TEAM,
    user: str = USER,
    role: str = typer.Option(..., "--role", help=f"Team role: {ROLES}"),
    organization: str | None = ORGANIZATION,
) -> None:
    """Change a member's role in a team."""
    remote = Remote.from_credentials()
    current = _team(remote, team, organization)
    answer = remote.set_team_member_role(
        current.id, user, role, organization=organization
    )

    if not _held(answer):
        console.print(f"{escape(user)} is {role} in {escape(current.name)}")


@members.command("remove")
def remove(
    team: str = TEAM,
    user: str = USER,
    organization: str | None = ORGANIZATION,
) -> None:
    """Take a member off a team; they stay in the organization."""
    remote = Remote.from_credentials()
    current = _team(remote, team, organization)
    answer = remote.remove_team_member(current.id, user, organization=organization)

    if not _held(answer):
        console.print(f"{escape(user)} removed from {escape(current.name)}")


app.add_typer(members, name="members")

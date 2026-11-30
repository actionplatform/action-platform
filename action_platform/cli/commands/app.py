"""`action-platform app …` — an app registered on the hosted platform: what it is, and removing it."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.local.repository import Repository
from action_platform.mcp.tools.remote.common import app_in_project, org_of
from action_platform.remote.client import Remote
from action_platform.remote.link import repo_key

app = typer.Typer(
    help="An app on the platform: its details, moving it between projects, removing it.",
    no_args_is_help=True,
)
console = Console()


def _current(remote: Remote) -> str:
    repo = Repository(Path.cwd())
    key = repo_key(repo.remote_url() if repo.exists() else "")

    for row in remote.apps():
        if key and repo_key(row.url) == key:
            return row.id

    raise ActionPlatformError(
        "this directory is not an app on the platform: pass the app id"
    )


@app.command("info")
def info(
    id: str | None = typer.Argument(
        None, help="App id from the platform's app list; default: this checkout"
    ),
) -> None:
    """platform.toml, current branch, latest tag and whether the clone is clean."""
    remote = Remote.from_credentials()
    found = remote.app(id or _current(remote))
    typer.echo(found.model_dump_json(indent=2, exclude_none=True))


@app.command("remove")
def remove(
    id: str = typer.Argument(..., help="App id from the platform's app list"),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Remove it; without it, only show what would go"
    ),
) -> None:
    """Remove an app from its project and drop the platform's clone. The repository on the code host stays. A dry run unless --yes."""
    remote = Remote.from_credentials()
    project, row = app_in_project(remote, id)

    if not yes:
        removal = remote.removal(project.id, row.id, org_of(project))
        console.print(
            f"dry run: would remove [bold]{escape(row.name)}[/bold] from project [bold]{escape(project.name)}[/bold]; pass --yes to apply"
        )

        for item in removal.lost:
            console.print(f"  loses {escape(item)}")

        for warning in removal.warnings:
            console.print(f"[yellow]{escape(warning)}[/yellow]")

        return

    answer = remote.remove_app(project.id, row.id, False, org_of(project))
    console.print(f"removed {', '.join(answer.removed) or row.name}")


@app.command("move")
def move(
    id: str = typer.Argument(..., help="App id from the platform's app list"),
    project: str = typer.Argument(..., help="Target project id or slug"),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show what would move where, without moving",
    ),
) -> None:
    """Move the app into another project of the same organization, keeping its id, scopes, deployments, releases, readiness, jobs, scans, CI link, code host and protection."""
    answer = Remote.from_credentials().move_apps([id], project, dry_run)
    verb = "would move" if answer.dry_run else "moved"

    for row in answer.apps:
        if not row.moved:
            console.print(
                f"{escape(row.name)} is already in {escape(row.to_project.name)}"
            )
            continue

        console.print(
            f"{escape(row.name)} {verb}: {escape(row.from_project.name)} → {escape(row.to_project.name)}"
        )

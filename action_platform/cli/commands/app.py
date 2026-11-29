"""`action-platform app …` — an app registered on the hosted platform."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.remote.client import Remote

app = typer.Typer(
    help="An app on the platform: moving it between projects.",
    no_args_is_help=True,
)
console = Console()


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

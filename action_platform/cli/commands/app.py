"""`action-platform apps …` — an app registered on the hosted platform: what it is, and removing it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.repository_identity import repository_key
from action_platform.mcp.tools.remote.common import app_in_project, org_of
from action_platform.remote.catalog import listing
from action_platform.remote.client import Remote
from action_platform.remote.schemas import ArchivedFilter

app = typer.Typer(
    help="An app on the platform: its details, moving it between projects, removing it.",
    no_args_is_help=True,
)
console = Console()
SHOWS = "`action-platform apps list`"
APP_HELP = "App id or name, as `action-platform apps list` shows"
FILTERS = ("exclude", "include", "only")
REACTIVATE = typer.Option(
    False, "--reactivate", help="Reactivate an archived app instead"
)


def _current(remote: Remote) -> str:
    repo = Repository(Path.cwd())
    key = repository_key(repo.remote_url() if repo.exists() else "")

    for row in remote.apps():
        if key and repository_key(row.url) == key:
            return row.id

    raise ActionPlatformError(
        "this directory is not an app on the platform: pass the app id"
    )


def _filter(archived: str) -> ArchivedFilter:
    if archived not in FILTERS:
        raise ActionPlatformError("--archived is exclude, include or only")

    return cast(ArchivedFilter, archived)


@app.command("list")
def list_apps(
    organization: str | None = typer.Option(
        None,
        "--organization",
        help="Organization id or slug; needed only when the token spans every organization",
    ),
    as_json: bool = typer.Option(False, "--json", help="Print the rows as JSON"),
    with_ci: bool = typer.Option(
        False,
        "--ci",
        help="Add the CI column: the kind of CI each app has, read in the same request",
    ),
    archived: str = typer.Option(
        "exclude",
        "--archived",
        help="exclude (default) leaves archived apps out, include lists them marked, only lists just them",
    ),
) -> None:
    """The apps the token reaches: id, name and project, in one request."""
    rows = listing(Remote.from_credentials(), organization, with_ci, _filter(archived))

    if as_json:
        typer.echo(
            json.dumps([row.model_dump(exclude_none=True) for row in rows], indent=2)
        )

        return

    table = Table("ID", "NAME", "PROJECT", *(["CI"] if with_ci else []))

    for row in rows:
        name = f"{row.name} (archived)" if row.archived else row.name
        values = [row.id, name, row.project, *([row.ci or "-"] if with_ci else [])]
        table.add_row(*(escape(v) for v in values))

    console.print(table)


@app.command("get")
def get(
    id: str | None = typer.Argument(None, help=f"{APP_HELP}; default: this checkout"),
) -> None:
    """platform.toml, current branch, latest tag and whether the clone is clean."""
    remote = Remote.from_credentials()
    target = (
        app_in_project(remote, id, True, SHOWS)[1].registry_id
        if id
        else _current(remote)
    )
    found = remote.app(target)
    typer.echo(found.model_dump_json(indent=2, exclude_none=True))


@app.command("sync")
def sync(
    id: str | None = typer.Argument(None, help=f"{APP_HELP}; default: this checkout"),
    reset: bool = typer.Option(
        False,
        "--reset",
        help="Drop the pending edits and read platform.toml again from the repository, deploy targets included",
    ),
) -> None:
    """Bring the platform's clone up to date with the repository."""
    remote = Remote.from_credentials()
    target = (
        app_in_project(remote, id, True, SHOWS)[1].registry_id
        if id
        else _current(remote)
    )
    answer = remote.sync_app(target, reset=reset)
    typer.echo(answer.model_dump_json(indent=2, exclude_none=True))


@app.command("remove")
def remove(
    id: str = typer.Argument(..., help=APP_HELP),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Remove an app from its project and drop the platform's clone. The repository on the code host stays. A dry run unless --yes."""
    yes = confirmed(yes, dry_run)
    remote = Remote.from_credentials()
    project, row = app_in_project(remote, id, True, SHOWS)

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
    id: str = typer.Argument(..., help=APP_HELP),
    project: str = typer.Argument(..., help="Target project id or slug"),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show what would move where, without moving",
    ),
) -> None:
    """Move the app into another project of the same organization, keeping its id, scopes, deployments, releases, readiness, jobs, scans, CI link, code host and protection."""
    remote = Remote.from_credentials()
    target = app_in_project(remote, id, True, SHOWS)[1].registry_id
    answer = remote.move_apps([target], project, dry_run)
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


def _archive(id: str, archived: bool) -> None:
    remote = Remote.from_credentials()
    project, row = app_in_project(remote, id, True, SHOWS, "include")
    remote.archive_app(project.id, row.id, archived, org_of(project))
    console.print(f"{escape(row.name)} {'archived' if archived else 'reactivated'}")


@app.command("archive")
def archive(
    id: str = typer.Argument(..., help=APP_HELP),
    reactivate: bool = REACTIVATE,
) -> None:
    """Archive the app: it leaves insights, delivery, risk and readiness totals, security counts and scans, scheduled jobs and CI-driven actions; its history stays. --reactivate brings it back."""
    _archive(id, not reactivate)


legacy = typer.Typer(help=app.info.help, no_args_is_help=True)
legacy.registered_commands.extend(app.registered_commands)
legacy.command("info")(get)

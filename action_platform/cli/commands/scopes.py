"""`action-platform scopes <verb>` — where an app's releases are deployed: read them here or on the platform, change them on the platform."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, confirmed
from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.config import Config
from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.scopes import CRITICALITIES, KINDS
from action_platform.remote import scopes as found
from action_platform.remote.client import Remote
from action_platform.remote.schemas import (
    AppRef,
    ApprovalHeld,
    ProjectRow,
    Scopes,
    ScopeSpecRow,
)

console = Console()

app = typer.Typer(
    help="Where an app's releases are deployed. list and get read `[[scopes]]` of platform.toml, or the platform's scopes with --app; create, update and delete change the platform's scopes and never edit platform.toml.",
    invoke_without_command=True,
)

NAME = typer.Argument(..., help="A scope name from `scopes list`")
READ_APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform the CLI is logged in to: read its scopes there; default: this checkout's `[[scopes]]`",
)
KIND = typer.Option(None, "--kind", help=f"One of: {', '.join(KINDS)}")
CRITICALITY = typer.Option(
    None,
    "--criticality",
    help=f"One of: {', '.join(CRITICALITIES)}; decides which releases the scope takes",
)


@app.callback()
def main(ctx: typer.Context, app_: str | None = READ_APP) -> None:
    """Where an app's releases are deployed."""
    if ctx.invoked_subcommand is None:
        listing(app_)


def _local() -> list[ScopeSpecRow]:
    config = Config.from_toml(Path.cwd() / CONFIG_FILE)

    return [
        ScopeSpecRow(name=s.name, kind=s.kind, criticality=s.criticality)
        for s in config.scopes
    ]


def _line(name: str, kind: str, criticality: str) -> None:
    console.print(
        f"[bold]{escape(name)}[/bold] {escape(kind)} [dim]{escape(criticality)}[/dim]"
    )


def _remote(app_: str | None) -> tuple[Remote, ProjectRow, AppRef, str | None]:
    remote, project, row = deploy_cmd._remote_app(app_)
    organization = project.organization.id if project.organization else None

    return remote, project, row, organization


def _checked(kind: str | None, criticality: str | None) -> None:
    if kind is not None and kind not in KINDS:
        raise ActionPlatformError(f"kind {kind!r} is not one of: {', '.join(KINDS)}")

    if criticality is not None and criticality not in CRITICALITIES:
        raise ActionPlatformError(
            f"criticality {criticality!r} is not one of: {', '.join(CRITICALITIES)}"
        )


def _report(answer: Scopes | ApprovalHeld) -> None:
    if isinstance(answer, ApprovalHeld):
        console.print(escape(answer.message))
        return

    for row in answer.items:
        _line(row.name, row.kind, row.criticality)


def listing(app_: str | None = READ_APP) -> None:
    """The scopes of this checkout's platform.toml (`[[scopes]]`; none means it does not deploy); with --app, the app's scopes on the platform."""
    if app_:
        remote, project, row, organization = _remote(app_)

        for scope in remote.scopes(project.id, row.id, organization).items:
            _line(scope.name, scope.kind, scope.criticality)

        return

    for scope in _local():
        _line(scope.name, scope.kind, scope.criticality)


def get(name: str = NAME, app_: str | None = READ_APP) -> None:
    """One scope as JSON: name, kind and criticality, from platform.toml or, with --app, the platform."""
    if app_:
        remote, project, row, organization = _remote(app_)
        scope = found.find(remote.scopes(project.id, row.id, organization).items, name)
        typer.echo(scope.model_dump_json(indent=2))

        return

    local = next((s for s in _local() if s.name == name), None)

    if local is None:
        raise ActionPlatformError(f"no scope {name!r} in platform.toml")

    typer.echo(local.model_dump_json(indent=2))


def create(
    name: str = typer.Argument(
        ..., help="Unique within the app: staging, prod-eu, nightly-jobs"
    ),
    kind: str | None = KIND,
    criticality: str = typer.Option(
        "low",
        "--criticality",
        help=f"One of: {', '.join(CRITICALITIES)}; decides which releases the scope takes",
    ),
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Create a scope of the app on the platform (needs project.manage). A dry run unless --yes. platform.toml is not edited: add `[[scopes]]` there by hand."""
    yes = confirmed(yes, dry_run)
    _checked(kind, criticality)
    remote, project, row, organization = _remote(app_)
    current = remote.scopes(project.id, row.id, organization).items

    if any(s.name == name for s in current):
        raise ActionPlatformError(f"scope {name!r} already exists on {row.name}")

    shown_kind = kind or "the kind of the app's project type"

    if not yes:
        console.print(
            f"would create scope {escape(name)} on {escape(row.name)}: kind {escape(shown_kind)}, criticality {escape(criticality)}"
        )
        console.print("dry run: run again with --yes to create it")

        return

    body = {"name": name, "criticality": criticality}

    if kind:
        body["kind"] = kind

    _report(remote.create_scope(project.id, row.id, body, organization))


def update(
    name: str = NAME,
    kind: str | None = KIND,
    criticality: str | None = CRITICALITY,
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Change a scope's kind or criticality on the platform; what is not given stays, and the name cannot change. A dry run unless --yes. Changing the criticality needs project.manage, the kind alone app.release. platform.toml is not edited."""
    yes = confirmed(yes, dry_run)
    _checked(kind, criticality)

    if kind is None and criticality is None:
        raise ActionPlatformError("give --kind or --criticality: nothing to change")

    remote, project, row, organization = _remote(app_)
    current = found.find(remote.scopes(project.id, row.id, organization).items, name)
    body = {
        "name": name,
        "kind": kind or current.kind,
        "criticality": criticality or current.criticality,
    }

    if not yes:
        console.print(f"would change scope {escape(name)} on {escape(row.name)}:")
        console.print(f"  kind {escape(current.kind)} -> {escape(body['kind'])}")
        console.print(
            f"  criticality {escape(current.criticality)} -> {escape(body['criticality'])}"
        )
        console.print("dry run: run again with --yes to change it")

        return

    _report(remote.update_scope(project.id, row.id, name, body, organization))


def delete(
    name: str = NAME,
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Delete a scope of the app on the platform, so deployments no longer accept it; refused while a deploy to it is running (needs project.manage). A dry run unless --yes. platform.toml is not edited."""
    yes = confirmed(yes, dry_run)
    remote, project, row, organization = _remote(app_)
    current = found.find(remote.scopes(project.id, row.id, organization).items, name)

    if not yes:
        console.print(
            f"would delete scope {escape(name)} ({escape(current.kind)}, {escape(current.criticality)}) from {escape(row.name)}"
        )
        console.print("dry run: run again with --yes to delete it")

        return

    _report(remote.delete_scope(project.id, row.id, name, organization))


app.command("list")(listing)
app.command("get")(get)
app.command("create")(create)
app.command("update")(update)
app.command("delete")(delete)

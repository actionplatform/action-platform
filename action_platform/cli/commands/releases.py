"""`action-platform releases <verb>` — cut a release, list and read what was cut, write its notes and check it can ship."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, confirmed
from action_platform.cli.commands import deploy as deploy_cmd, release as release_cmd
from action_platform.core.release.tags import normalize_tag
from action_platform.remote import releases as found
from action_platform.remote.schemas import ReleaseRow

console = Console()

app = typer.Typer(
    help="Releases: cut one, list and read what was cut, write its notes and check it can reach a scope.",
    invoke_without_command=True,
)

VERSION = typer.Argument(
    ...,
    help="A release from `releases list`: v1.4.0, web/v1.4.0; a bare 1.4.0 means v1.4.0",
)


@app.callback()
def main(ctx: typer.Context, app_: str | None = deploy_cmd.APP) -> None:
    """The releases of the app on the platform, newest first."""
    if ctx.invoked_subcommand is None:
        listing(app_)


def _rows(app_: str | None) -> list[ReleaseRow]:
    remote, _, row = deploy_cmd._remote_app(app_)

    return remote.releases(row.id)


def listing(app_: str | None = deploy_cmd.APP) -> None:
    """The app's releases as the platform knows them from its tags. Platform only: it needs `action-platform login`, and --app names another app."""
    for row in _rows(app_):
        marks = [
            m
            for m, on in (("pre-release", row.prerelease), ("latest", row.latest))
            if on
        ]
        tail = f"  ({', '.join(marks)})" if marks else ""
        console.print(
            f"{escape(row.tag)}  {escape(row.date or '')}  {escape((row.sha or '')[:8])}{tail}"
        )


def get(version: str = VERSION, app_: str | None = deploy_cmd.APP) -> None:
    """One release of the app as JSON: version, tag, sha, date, whether it is a pre-release and whether it is the latest."""
    typer.echo(found.find(_rows(app_), version).model_dump_json(indent=2))


def notes(
    tag: str = typer.Argument(..., help="A release from `releases list`"),
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Release notes written by the organization's AI provider from the release's changelog, commits and pull requests. A dry run unless --yes: it shows the notes, and --yes writes them on the code host's release (needs app.release)."""
    yes = confirmed(yes, dry_run)
    remote, project, row = deploy_cmd._remote_app(app_)
    organization = project.organization.id if project.organization else None
    tag = normalize_tag(tag)
    answer = remote.release_notes(project.id, row.id, tag, not yes, None, organization)

    if answer.body is None:
        console.print(
            f"the notes of {escape(tag)} are still being written ({escape(answer.status)}): run again in a few minutes"
        )
        return

    console.print(escape(answer.body), highlight=False)

    for dropped in answer.dropped:
        console.print(
            f"[dim]dropped {escape(dropped.field)}: {escape(dropped.reason)}[/dim]"
        )

    if yes and answer.url:
        console.print(f"written: {escape(answer.url)}")
    elif not yes:
        console.print("dry run: run again with --yes to write them on the release")


app.command("create")(release_cmd.create)
app.command("list")(listing)
app.command("get")(get)
app.command("notes")(notes)
app.command("readiness")(deploy_cmd.readiness)

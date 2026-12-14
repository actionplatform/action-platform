"""`action-platform events <verb>` — the organization's event stream: agent sessions, pull requests, CI runs, deployments and approvals as they change."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.remote.client import Remote
from action_platform.remote.resources.events import matches
from action_platform.remote.schemas import PlatformEvent

console = Console()

app = typer.Typer(
    help="The organization's events on what your token reaches: agent sessions, pull requests, CI runs, deployments and approvals.",
    no_args_is_help=True,
)

AFTER = typer.Option(
    None, "--after", help="Start after this event id; default: from the newest one"
)
KIND = typer.Option(
    None,
    "--kind",
    help="session, pull_request, ci_run, deployment, approval or one exact kind such as session.closed",
)
ORGANIZATION = typer.Option(
    None,
    "--organization",
    help="Organization id or slug, for a token that spans every one",
)
JSON = typer.Option(False, "--json", help="Print each event as one JSON line")


def _print(event: PlatformEvent, as_json: bool) -> None:
    if as_json:
        typer.echo(event.model_dump_json())

        return

    console.print(
        f"[dim]{event.id} {escape(str(event.created_at))}[/dim] [bold]{escape(event.kind)}[/bold] "
        f"{escape(event.title or '')} [dim]{escape(event.status or '')} {escape(event.subject_id)}[/dim]"
    )


def follow(
    after: int | None = AFTER,
    kind: str | None = KIND,
    organization: str | None = ORGANIZATION,
    as_json: bool = JSON,
) -> None:
    """Print the events as they arrive, reconnecting from the last one when the stream closes; Ctrl-C stops."""
    remote = Remote.from_credentials()
    last = after

    try:
        while True:
            for event in remote.events(last, organization=organization):
                last = event.id

                if matches(event, kind):
                    _print(event, as_json)
    except KeyboardInterrupt:
        return


def poll(
    after: int | None = AFTER,
    wait: float = typer.Option(
        0.0, "--wait", help="Seconds to wait for new events, at most 10"
    ),
    kind: str | None = KIND,
    organization: str | None = ORGANIZATION,
    as_json: bool = JSON,
) -> None:
    """Print the events after --after once and stop; the last id read is the next --after."""
    found = Remote.from_credentials().poll_events(after, wait, kind, organization)

    if as_json:
        typer.echo(found.model_dump_json(indent=2))

        return

    if not found.items:
        console.print("no events")

    for event in found.items:
        _print(event, False)

    if found.last_id is not None:
        console.print(f"[dim]next: --after {found.last_id}[/dim]")


app.command("follow")(follow)
app.command("poll")(poll)

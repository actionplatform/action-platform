"""`action-platform logs <verb>` — the log lines of an app in one scope, read by the platform."""

from __future__ import annotations

import time

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.observe import APP, FILTER, LIMIT, SCOPE, SINCE, read, when
from action_platform.remote.schemas import ObserveView

TAIL_MINUTES = 15
TAIL_POLL_SECONDS = 5.0
TAIL_MAX_SECONDS = 600

console = Console()

app = typer.Typer(
    help="The log lines of an app in one scope, read by the platform.",
    no_args_is_help=True,
)


def _print(found: ObserveView) -> int | None:
    """Every line, oldest first; the newest timestamp printed."""
    newest: int | None = None

    for observation in found.observations:
        for line in observation.items:
            stamp = int(line.get("timestamp") or 0)
            newest = max(newest or 0, stamp)
            console.print(
                f"[dim]{when(stamp)}[/dim] [bold]{escape(observation.target)}[/bold] "
                f"{escape(str(line.get('message', '')).rstrip())}"
            )

    return newest


@app.command()
def query(
    app_: str | None = APP,
    scope: str = SCOPE,
    since: int = SINCE,
    limit: int = LIMIT,
    filter: str | None = FILTER,
) -> None:
    """The app's log lines in the scope over the last --since minutes."""
    _print(read(app_, "logs", scope, since, limit, filter))


@app.command()
def tail(
    app_: str | None = APP,
    scope: str = SCOPE,
    limit: int = LIMIT,
    filter: str | None = FILTER,
    seconds: int = typer.Option(
        TAIL_MAX_SECONDS,
        "--seconds",
        min=1,
        max=TAIL_MAX_SECONDS,
        help="Stop following after this long, at most 10 minutes",
    ),
) -> None:
    """The last 15 minutes of the app's log, then new lines every 5 seconds until --seconds pass or Ctrl-C."""
    after = _print(read(app_, "logs", scope, TAIL_MINUTES, limit, filter))
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        time.sleep(TAIL_POLL_SECONDS)
        found = read(app_, "logs", scope, TAIL_MINUTES, limit, filter, after)
        after = _print(found) or after

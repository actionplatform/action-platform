"""`action-platform traces <verb>` — the request traces of an app in one scope, read by the platform."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.observe import APP, FILTER, LIMIT, SCOPE, SINCE, read, when

console = Console()

app = typer.Typer(
    help="The request traces of an app in one scope, read by the platform.",
    no_args_is_help=True,
)


@app.command("list")
def listing(
    app_: str | None = APP,
    scope: str = SCOPE,
    since: int = SINCE,
    limit: int = LIMIT,
    filter: str | None = FILTER,
) -> None:
    """The app's traces in the scope over the last --since minutes: when, name, duration, status."""
    found = read(app_, "traces", scope, since, limit, filter)

    for observation in found.observations:
        for trace in observation.items:
            duration = trace.get("duration_ms")
            took = f"{duration:.0f} ms" if isinstance(duration, int | float) else "-"
            console.print(
                f"[dim]{when(trace.get('started_at'))}[/dim] {escape(str(trace.get('name', '')))} "
                f"{took} {escape(str(trace.get('status', '')))} [dim]{escape(str(trace.get('id', '')))}[/dim]"
            )

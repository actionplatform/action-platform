"""What the logs, traces and alerts commands share: the app on the platform, one read of a signal, and the honest answer when nothing reads it."""

from __future__ import annotations

from datetime import datetime, timezone

import typer

from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.exception import ActionPlatformError
from action_platform.remote.schemas import ObserveView

APP = typer.Option(
    None,
    "--app",
    help="App id or name on the platform the CLI is logged in to; default: this checkout's",
)
SCOPE = typer.Option(..., "--scope", help="A scope name from `scopes list`: dev, prod")
SINCE = typer.Option(60, "--since", min=1, max=1440, help="Minutes back, at most a day")
LIMIT = typer.Option(
    100, "--limit", min=1, max=500, help="Items per target, at most 500"
)
FILTER = typer.Option(None, "--filter", help="Only what matches this text")


def read(
    app: str | None,
    signal: str,
    scope: str,
    since: int,
    limit: int,
    filter: str | None = None,
    after: int | None = None,
) -> ObserveView:
    """One read of `signal`; refused with the platform's reason when nothing reads it for this app."""
    remote, project, row = deploy_cmd._remote_app(app)
    organization = project.organization.id if project.organization else None
    found = remote.observe(
        project.id, row.id, signal, scope, since, limit, filter, after, organization
    )

    if not found.available:
        raise ActionPlatformError(found.detail or f"nothing reads this app's {signal}")

    return found


def when(millis: int | None) -> str:
    if not millis:
        return "-"

    return datetime.fromtimestamp(millis / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

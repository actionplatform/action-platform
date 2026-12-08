"""`action-platform metrics <verb>` — figures of the platform the CLI is logged in to and of the apps it runs; JSON on stdout."""

from __future__ import annotations

import re

import typer

from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.cli.observe import APP, SCOPE
from action_platform.core.exception import ActionPlatformError
from action_platform.core.observe import MAX_SINCE_MINUTES, METRICS
from action_platform.core.periods import WINDOWS, days
from action_platform.mcp.tools.remote.metrics import read
from action_platform.remote.client import Remote

SECTIONS = ("overview", "delivery", "risk")
ORGANIZATION = typer.Option(
    None,
    "--organization",
    help="Organization id or slug, for a token that spans every one; default: the only one you belong to",
)

app = typer.Typer(
    help="Figures of the platform you are logged in to: delivery metrics over the projects you see, and the runtime metrics of an app.",
    no_args_is_help=True,
)


@app.command()
def delivery(
    section: str = typer.Option(
        "delivery", "--section", help=f"One of: {', '.join(SECTIONS)}"
    ),
    since: str = typer.Option(
        "30d",
        "--since",
        help=f"One of: {', '.join(WINDOWS)}; compared with the same span before",
    ),
    project: str | None = typer.Option(
        None, help="Project id or slug; omitted, the whole organization"
    ),
    page: int = typer.Option(1, help="Page of the section's table"),
    organization: str | None = ORGANIZATION,
) -> None:
    """Delivery metrics (DORA, lead time, release cadence, CI health) over the projects you see; --section overview or risk reads the other tabs."""
    if section not in SECTIONS:
        raise ActionPlatformError(
            f"section {section!r} is not one of: {', '.join(SECTIONS)}"
        )

    found = read(
        Remote.from_credentials(),
        section,
        days(since),
        project,
        page,
        25,
        organization,
    )

    typer.echo(found.model_dump_json(indent=2, exclude_none=True))


UNITS = {"m": 1, "h": 60, "d": 24 * 60}


def minutes(since: str) -> int:
    """`30m`, `24h`, `1d` or plain minutes as minutes, at most a day."""
    found = re.fullmatch(r"(\d+)([mhd]?)", since.strip().lower())

    if found is None:
        raise ActionPlatformError(
            f"since {since!r} is not minutes, hours or days: 90, 90m, 24h or 1d"
        )

    total = int(found.group(1)) * UNITS[found.group(2) or "m"]

    if not 1 <= total <= MAX_SINCE_MINUTES:
        raise ActionPlatformError(
            f"since {since!r} is out of range: 1 minute to {MAX_SINCE_MINUTES // 60} hours"
        )

    return total


@app.command()
def query(
    metric: str = typer.Argument(..., help=f"One of: {', '.join(METRICS)}"),
    app_: str | None = APP,
    scope: str = SCOPE,
    since: str = typer.Option(
        "1h", "--since", help="How far back: 90m, 24h or 1d; at most a day"
    ),
) -> None:
    """The app's metric in the scope over the last --since, one series per target; JSON on stdout."""
    window = minutes(since)
    remote, project, row = deploy_cmd._remote_app(app_)
    organization = project.organization.id if project.organization else None
    found = remote.metrics(project.id, row.id, scope, metric, window, organization)

    if not found.available:
        raise ActionPlatformError(found.detail or "nothing reads this app's metrics")

    typer.echo(found.model_dump_json(indent=2, exclude_none=True))

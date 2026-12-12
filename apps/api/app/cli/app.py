"""Typer app assembly."""

import os
import sys

import typer

from action_platform.bootstrap import bootstrap
from action_platform.core.exception import ActionPlatformError
from action_platform.core.security.destination import NetworkPolicy, guard_networks
from app import api_version
from app.cli import (
    db as db_cmd,
    email as email_cmd,
    serve as serve_cmd,
    setup as setup_cmd,
    slugs as slugs_cmd,
    tokens as tokens_cmd,
    users as users_cmd,
    worker as worker_cmd,
)

app = typer.Typer(
    name="action-platform-api",
    help="The hosted Action Platform: API server, job worker, database, users and tokens.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)

app.command("serve")(serve_cmd.run)
app.command("worker")(worker_cmd.run)
app.command("email-preview")(email_cmd.email_preview)
app.add_typer(db_cmd.app, name="db")
app.add_typer(users_cmd.app, name="users")
app.add_typer(tokens_cmd.app, name="tokens")
app.add_typer(setup_cmd.app, name="setup")
app.add_typer(slugs_cmd.app, name="slugs")


def main() -> None:
    bootstrap("api", version=api_version())
    guard_networks(NetworkPolicy.from_env(os.environ))

    try:
        app()
    except ActionPlatformError as e:
        typer.echo(f"error: {e}", err=True)
        sys.exit(1)

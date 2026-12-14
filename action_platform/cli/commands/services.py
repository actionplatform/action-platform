"""`action-platform services <service> <verb>` — the services of an app on the platform; `services secrets` keeps one value per name and scope in the organization's default backend and never shows it."""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.cli.commands import deploy as deploy_cmd, service as service_cmd
from action_platform.remote.client import Remote
from action_platform.remote.schemas import SecretRow

console = Console()

app = typer.Typer(
    help="The services of an app on the platform, such as its secrets.",
    no_args_is_help=True,
)

secrets = typer.Typer(
    help="An app's secrets: one value per name and scope, kept in the organization's default backend, never shown back.",
    no_args_is_help=True,
)

tokens = typer.Typer(
    help="An app's runtime tokens: read-only, one scope each, never shown again after they are issued.",
    no_args_is_help=True,
)

SECRET = typer.Argument(
    ..., help="A secret name, or its id from `services secrets list`"
)
SCOPES = typer.Option(
    None, "--scope", "-s", help="A scope of the app; repeat for several"
)
STDIN = typer.Option(
    False, "--stdin", help="Read the value from standard input instead of a prompt"
)
FILE = typer.Option(
    None,
    "--file",
    exists=True,
    dir_okay=False,
    readable=True,
    help="Read the value from this file instead of a prompt",
)


def _app(app_: str | None) -> tuple[Remote, str, str]:
    remote, project, row = deploy_cmd._remote_app(app_)

    return remote, project.id, row.id


def value(stdin: bool, file: Path | None = None) -> str:
    """The value from standard input, a file or a hidden prompt; never echoed."""
    if stdin and file is not None:
        raise typer.BadParameter("give --stdin or --file, not both")

    if stdin:
        return sys.stdin.read().rstrip("\n")

    if file is not None:
        return file.read_text(encoding="utf-8").removesuffix("\n")

    return typer.prompt("Value", hide_input=True)


def show(row: SecretRow) -> None:
    states = ", ".join(
        f"{escape(s.scope)} {escape(s.state)}"
        + (f" ({escape(s.error)})" if s.error else "")
        for s in row.scopes
    )
    console.print(
        f"[bold]{escape(row.name)}[/bold] [dim]{escape(row.id)}[/dim] v{row.version}  {states}"
    )


def listing(app_: str | None = deploy_cmd.APP) -> None:
    """The app's secrets with the state of each scope; never a value."""
    remote, project_id, app_id = _app(app_)

    for row in remote.secrets(project_id, app_id).items:
        show(row)


def get(secret: str = SECRET, app_: str | None = deploy_cmd.APP) -> None:
    """One secret: version, who changed it and the state of each scope; never a value."""
    remote, project_id, app_id = _app(app_)
    found = remote.find_secret(project_id, app_id, secret)
    row = remote.get_secret(project_id, app_id, found.id)
    show(row)
    console.print(
        f"created {row.created_at:%Y-%m-%d %H:%M} by {escape(row.created_by or '-')}, "
        f"updated {row.updated_at:%Y-%m-%d %H:%M} by {escape(row.updated_by or '-')}"
    )


def create(
    name: str = typer.Argument(..., help="Secret name, such as DB_URL"),
    scopes: list[str] | None = SCOPES,
    stdin: bool = STDIN,
    file: Path | None = FILE,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Register a new secret on one or several scopes (needs secrets.write, and app.release for a scope of criticality medium or above). The value is prompted for, hidden, or read from --stdin or --file."""
    if not scopes:
        raise typer.BadParameter("a new secret needs at least one --scope")

    remote, project_id, app_id = _app(app_)

    if any(row.name == name for row in remote.secrets(project_id, app_id).items):
        raise typer.BadParameter(
            f"secret {name} already exists in this app: use `services secrets update {name}`"
        )

    show(remote.create_secret(project_id, app_id, name, value(stdin, file), scopes))


def update(
    secret: str = SECRET,
    scopes: list[str] | None = SCOPES,
    stdin: bool = STDIN,
    file: Path | None = FILE,
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Write a new value as a new version (needs secrets.write, and app.release for a scope of criticality medium or above). Without --scope the scopes stay; with --scope they are replaced, a scope left out losing its value, which is a dry run unless --yes."""
    remote, project_id, app_id = _app(app_)
    row = remote.find_secret(project_id, app_id, secret)
    current = [s.scope for s in row.scopes]
    dropped = [scope for scope in current if scope not in (scopes or current)]

    if dropped and not confirmed(yes, dry_run):
        console.print(
            f"would update {escape(row.name)} and remove its value from {escape(', '.join(dropped))}"
        )
        console.print("dry run: run again with --yes to update it")

        return

    show(
        remote.overwrite_secret(
            project_id, app_id, row.id, value(stdin, file), scopes or current
        )
    )


def retry(
    secret: str = SECRET,
    scope: str = typer.Argument(..., help="The pending or failed scope"),
    ask: bool = typer.Option(
        False,
        "--value",
        help="Prompt for the value; without it the current version is copied from an applied scope",
    ),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Write a scope of a secret again after it failed (needs secrets.write)."""
    remote, project_id, app_id = _app(app_)
    row = remote.find_secret(project_id, app_id, secret)
    given = value(False) if ask else None
    show(remote.retry_secret(project_id, app_id, row.id, scope, given))


def delete(
    secret: str = SECRET,
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Remove a secret's value from every scope, then the secret (needs secrets.delete). A dry run unless --yes."""
    yes = confirmed(yes, dry_run)
    remote, project_id, app_id = _app(app_)
    row = remote.find_secret(project_id, app_id, secret)

    if not yes:
        console.print(f"would delete secret {escape(row.name)} from every scope")
        console.print("dry run: run again with --yes to delete it")

        return

    remote.delete_secret(project_id, app_id, row.id)
    console.print(f"deleted {escape(row.name)}")


def log(
    limit: int = typer.Option(50, "--limit", min=1, max=500),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Every write to the app's secrets, newest first (needs secrets.audit)."""
    remote, project_id, app_id = _app(app_)

    for row in remote.secrets_access_log(project_id, app_id, limit).items:
        console.print(
            f"{row.created_at:%Y-%m-%d %H:%M} {escape(row.action)} {escape(row.name)} "
            f"{escape(row.scope) or '-'} {escape(row.outcome)}"
        )


def set_(
    name: str = typer.Argument(..., help="Secret name, such as DB_URL"),
    scopes: list[str] | None = SCOPES,
    secret: str | None = typer.Option(
        None, "--id", help="Overwrite this secret (id from `services secrets list`)"
    ),
    stdin: bool = STDIN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Create the secret when the name is new in the app, else write a new value to it (needs secrets.write)."""
    remote, project_id, app_id = _app(app_)
    ref = secret or name
    rows = remote.secrets(project_id, app_id).items
    known = any(row.id == ref or row.name == ref for row in rows)

    if not known:
        if not scopes:
            raise typer.BadParameter("a new secret needs at least one --scope")

        show(remote.create_secret(project_id, app_id, name, value(stdin), scopes))

        return

    row = remote.find_secret(project_id, app_id, ref)
    show(remote.overwrite_secret(project_id, app_id, row.id, value(stdin), scopes))


def _networks(cidrs: list[str]) -> str:
    return f"  from {escape(', '.join(cidrs))}" if cidrs else ""


def tokens_list(app_: str | None = deploy_cmd.APP) -> None:
    """The app's runtime tokens, newest first; never the token itself."""
    remote, project_id, app_id = _app(app_)

    for row in remote.runtime_tokens(project_id, app_id).items:
        state = (
            f"revoked {row.revoked_at:%Y-%m-%d %H:%M}"
            if row.revoked_at
            else f"last used {row.last_used_at:%Y-%m-%d %H:%M} from {escape(row.last_address or 'unknown')}"
            if row.last_used_at
            else "never used"
        )
        expiry = (
            f"  expires {row.expires_at:%Y-%m-%d %H:%M}"
            if row.expires_at and not row.revoked_at
            else ""
        )
        console.print(
            f"[bold]{escape(row.name)}[/bold] [dim]{escape(row.id)}[/dim] "
            f"{escape(row.scope)} {escape(row.prefix)}...  {state}{expiry}{_networks(row.allowed_cidrs)}"
        )


def tokens_create(
    scope: str = typer.Argument(..., help="The one scope the token reads"),
    name: str = typer.Option("", "--name", help="A label; the scope when empty"),
    expires_in_days: int | None = typer.Option(
        None,
        "--expires-in-days",
        min=1,
        max=3650,
        help="Stop working after this many days; the organization's maximum, or 90 days, when left out",
    ),
    allow: list[str] | None = typer.Option(
        None,
        "--allow",
        help="A network (CIDR or address) the token may be read from; repeat for several. Recommended: without it the token is read from anywhere",
    ),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Issue a read-only runtime token for one scope (needs secrets.token); it always expires, and limiting it with --allow is recommended. The token is printed once: store it in the application's environment, never in a file, a commit or a chat."""
    remote, project_id, app_id = _app(app_)
    issued = remote.issue_runtime_token(
        project_id, app_id, scope, name, expires_in_days, allow or []
    )
    expiry = (
        f", expires {issued.expires_at:%Y-%m-%d %H:%M} UTC" if issued.expires_at else ""
    )
    console.print(
        f"runtime token {escape(issued.name)} [dim]{escape(issued.id)}[/dim] for scope {escape(issued.scope)}{expiry}"
    )

    if issued.allowed_cidrs:
        console.print("read only from " + ", ".join(issued.allowed_cidrs))

    console.print("shown once, store it now:", style="yellow")
    typer.echo(issued.token)


def tokens_delete(
    token: str = typer.Argument(
        ..., help="A runtime token id from `services secrets tokens list`"
    ),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Revoke a runtime token for good (needs secrets.token). A dry run unless --yes."""
    yes = confirmed(yes, dry_run)
    remote, project_id, app_id = _app(app_)

    if not yes:
        console.print(f"would revoke runtime token {escape(token)}")
        console.print("dry run: run again with --yes to revoke it")

        return

    remote.revoke_runtime_token(project_id, app_id, token)
    console.print(f"revoked {escape(token)}")


secrets.command("list")(listing)
secrets.command("get")(get)
secrets.command("create")(create)
secrets.command("update")(update)
secrets.command("retry")(retry)
secrets.command("delete")(delete)
secrets.command("log")(log)

tokens.command("list")(tokens_list)
tokens.command("create")(tokens_create)
tokens.command("delete")(tokens_delete)

secrets.add_typer(tokens, name="tokens")
app.add_typer(secrets, name="secrets")

app.command("add")(service_cmd.add)
app.command("list")(service_cmd.list_)

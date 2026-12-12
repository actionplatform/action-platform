"""`action-platform secrets <verb>` — an app's secrets on the platform: values are written to the organization's default backend and never shown."""

from __future__ import annotations

import sys

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.remote.client import Remote
from action_platform.remote.schemas import SecretRow

console = Console()

app = typer.Typer(
    help="An app's secrets on the platform: one value per name and scope, kept in the organization's default backend, never shown back.",
    no_args_is_help=True,
)

SECRET = typer.Argument(..., help="A secret id from `secrets list`")
SCOPES = typer.Option(
    None, "--scope", "-s", help="A scope of the app; repeat for several"
)
STDIN = typer.Option(
    False, "--stdin", help="Read the value from standard input instead of a prompt"
)


def _app(app_: str | None) -> tuple[Remote, str, str]:
    remote, project, row = deploy_cmd._remote_app(app_)

    return remote, project.id, row.id


def _value(stdin: bool) -> str:
    if stdin:
        return sys.stdin.read().rstrip("\n")

    return typer.prompt("Value", hide_input=True)


def _show(row: SecretRow) -> None:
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
        _show(row)


def set_(
    name: str = typer.Argument(..., help="Secret name, such as DB_URL"),
    scopes: list[str] | None = SCOPES,
    secret: str | None = typer.Option(
        None, "--id", help="Overwrite this secret (id from `secrets list`)"
    ),
    stdin: bool = STDIN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Register a secret on one or several scopes, or overwrite one with --id as a new version (needs secrets.manage). The value is prompted for, hidden, or read from --stdin."""
    remote, project_id, app_id = _app(app_)
    value = _value(stdin)

    if secret is not None:
        _show(
            remote.overwrite_secret(project_id, app_id, secret, value, scopes or None)
        )

        return

    if not scopes:
        raise typer.BadParameter("a new secret needs at least one --scope")

    _show(remote.create_secret(project_id, app_id, name, value, scopes))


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
    """Write a scope of a secret again after it failed (needs secrets.manage)."""
    remote, project_id, app_id = _app(app_)
    value = _value(False) if ask else None
    _show(remote.retry_secret(project_id, app_id, secret, scope, value))


def delete(
    secret: str = SECRET,
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Remove a secret's value from every scope, then the secret (needs secrets.manage). A dry run unless --yes."""
    yes = confirmed(yes, dry_run)
    remote, project_id, app_id = _app(app_)

    if not yes:
        console.print(f"would delete secret {escape(secret)} from every scope")
        console.print("dry run: run again with --yes to delete it")

        return

    remote.delete_secret(project_id, app_id, secret)
    console.print(f"deleted {escape(secret)}")


def log(
    limit: int = typer.Option(50, "--limit", min=1, max=500),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Every write to the app's secrets, newest first (needs secrets.manage)."""
    remote, project_id, app_id = _app(app_)

    for row in remote.secrets_access_log(project_id, app_id, limit).items:
        console.print(
            f"{row.created_at:%Y-%m-%d %H:%M} {escape(row.action)} {escape(row.name)} "
            f"{escape(row.scope) or '-'} {escape(row.outcome)}"
        )


def connections() -> None:
    """The organization's secret connections and the backends installed plugins provide (needs org.manage)."""
    found = Remote.from_credentials().secret_connections()

    for row in found.items:
        default = " default" if row.is_default else ""
        console.print(
            f"[bold]{escape(row.name)}[/bold] {escape(row.plugin)} {escape(row.state)}{default}"
        )

    console.print(
        "backends: " + (", ".join(escape(b.slug) for b in found.backends) or "none")
    )


def tokens(app_: str | None = deploy_cmd.APP) -> None:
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


def issue(
    scope: str = typer.Argument(..., help="The one scope the token reads"),
    name: str = typer.Option("", "--name", help="A label; the scope when empty"),
    expires_in_days: int | None = typer.Option(
        None,
        "--expires-in-days",
        min=1,
        max=3650,
        help="Stop working after this many days; never, or the organization's maximum, when left out",
    ),
    allow: list[str] | None = typer.Option(
        None,
        "--allow",
        help="A network (CIDR or address) the token may be read from; repeat for several, anywhere when left out",
    ),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Issue a read-only runtime token for one scope (needs secrets.manage). The token is printed once: store it in the application's environment."""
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


def revoke(
    token: str = typer.Argument(..., help="A runtime token id from `secrets tokens`"),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """Revoke a runtime token for good (needs secrets.manage). A dry run unless --yes."""
    yes = confirmed(yes, dry_run)
    remote, project_id, app_id = _app(app_)

    if not yes:
        console.print(f"would revoke runtime token {escape(token)}")
        console.print("dry run: run again with --yes to revoke it")

        return

    remote.revoke_runtime_token(project_id, app_id, token)
    console.print(f"revoked {escape(token)}")


def policy() -> None:
    """The organization's maximum runtime token lifetime (needs org.manage)."""
    _print_policy(Remote.from_credentials().secret_policy().runtime_token_max_days)


def cap(
    days: int | None = typer.Argument(
        None,
        min=1,
        max=3650,
        help="The longest a runtime token issued from now on may live, in days",
    ),
    unlimited: bool = typer.Option(
        False, "--unlimited", help="Lift the cap: tokens live until revoked"
    ),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Cap the lifetime of the organization's runtime tokens, or lift it with --unlimited (needs org.manage). A dry run unless --yes."""
    if (days is None) == (not unlimited):
        raise typer.BadParameter("give a number of days or --unlimited")

    if not confirmed(yes, dry_run):
        console.print(f"would set the runtime token maximum to {_lifetime(days)}")
        console.print("dry run: run again with --yes to change it")

        return

    remote = Remote.from_credentials()
    _print_policy(remote.set_secret_policy(days).runtime_token_max_days)


def _networks(cidrs: list[str]) -> str:
    return f"  from {escape(', '.join(cidrs))}" if cidrs else ""


def _lifetime(days: int | None) -> str:
    return f"{days} days" if days is not None else "unlimited"


def _print_policy(days: int | None) -> None:
    console.print(f"runtime token maximum lifetime: {_lifetime(days)}")


app.command("list")(listing)
app.command("set")(set_)
app.command("retry")(retry)
app.command("delete")(delete)
app.command("log")(log)
app.command("connections")(connections)
app.command("tokens")(tokens)
app.command("issue")(issue)
app.command("revoke")(revoke)
app.command("policy")(policy)
app.command("cap")(cap)

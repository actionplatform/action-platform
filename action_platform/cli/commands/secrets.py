"""`action-platform secrets <verb>` — the organization's secret connections and runtime token policy, and an app's runtime tokens; an app's secrets themselves are `services secrets`."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli import alias
from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.cli.commands import deploy as deploy_cmd, services as services_cmd
from action_platform.remote.client import Remote

console = Console()

app = typer.Typer(
    help="Secret connections, runtime tokens and their policy; an app's secrets are under `services secrets`.",
    no_args_is_help=True,
)


def _app(app_: str | None) -> tuple[Remote, str, str]:
    remote, project, row = deploy_cmd._remote_app(app_)

    return remote, project.id, row.id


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


def revoke(
    token: str = typer.Argument(..., help="A runtime token id from `secrets tokens`"),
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


for old, new, target in (
    ("list", "list", services_cmd.listing),
    ("set", "create", services_cmd.set_),
    ("retry", "retry", services_cmd.retry),
    ("delete", "delete", services_cmd.delete),
    ("log", "log", services_cmd.log),
):
    app.command(old, hidden=True)(
        alias.command(f"secrets {old}", f"services secrets {new}", target)
    )

app.command("connections")(connections)
app.command("tokens")(tokens)
app.command("issue")(issue)
app.command("revoke")(revoke)
app.command("policy")(policy)
app.command("cap")(cap)

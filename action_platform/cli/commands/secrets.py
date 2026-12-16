"""`action-platform secrets <verb>` — the organization's secret connections and runtime token policy; an app's secrets and runtime tokens are `services secrets`."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli import alias
from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.cli.commands import services as services_cmd
from action_platform.remote.client import Remote

console = Console()

app = typer.Typer(
    help="Secret connections and the runtime token policy; an app's secrets and runtime tokens are under `services secrets`.",
    no_args_is_help=True,
)

policy = typer.Typer(
    help="The organization's runtime token policy: the longest a token may live.",
)


def connections() -> None:
    """The organization's secret connections and the backends installed plugins provide (needs connect.manage)."""
    found = Remote.from_credentials().secret_connections()

    for row in found.items:
        default = " default" if row.is_default else ""
        console.print(
            f"[bold]{escape(row.name)}[/bold] {escape(row.plugin)} {escape(row.state)}{default}"
        )

    console.print(
        "backends: " + (", ".join(escape(b.slug) for b in found.backends) or "none")
    )


@policy.callback(invoke_without_command=True)
def policy_main(ctx: typer.Context) -> None:
    """The organization's runtime token policy: the longest a token may live."""
    if ctx.invoked_subcommand is None:
        alias.notice("secrets policy", "secrets policy get")
        policy_get()


def policy_get() -> None:
    """The organization's maximum runtime token lifetime (needs settings.manage)."""
    _print_policy(Remote.from_credentials().secret_policy().runtime_token_max_days)


def policy_update(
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
    """Cap the lifetime of the organization's runtime tokens, or lift it with --unlimited (needs settings.manage). A dry run unless --yes."""
    if (days is None) == (not unlimited):
        raise typer.BadParameter("give a number of days or --unlimited")

    if not confirmed(yes, dry_run):
        console.print(f"would set the runtime token maximum to {_lifetime(days)}")
        console.print("dry run: run again with --yes to change it")

        return

    remote = Remote.from_credentials()
    _print_policy(remote.set_secret_policy(days).runtime_token_max_days)


def _lifetime(days: int | None) -> str:
    return f"{days} days" if days is not None else "unlimited"


def _print_policy(days: int | None) -> None:
    console.print(f"runtime token maximum lifetime: {_lifetime(days)}")


for old, new, target in (
    ("list", "services secrets list", services_cmd.listing),
    ("set", "services secrets create", services_cmd.set_),
    ("retry", "services secrets retry", services_cmd.retry),
    ("delete", "services secrets delete", services_cmd.delete),
    ("log", "services secrets log", services_cmd.log),
    ("tokens", "services secrets tokens list", services_cmd.tokens_list),
    ("issue", "services secrets tokens create", services_cmd.tokens_create),
    ("revoke", "services secrets tokens delete", services_cmd.tokens_delete),
    ("cap", "secrets policy update", policy_update),
):
    app.command(old, hidden=True)(alias.command(f"secrets {old}", new, target))

policy.command("get")(policy_get)
policy.command("update")(policy_update)

app.command("connections")(connections)
app.add_typer(policy, name="policy")

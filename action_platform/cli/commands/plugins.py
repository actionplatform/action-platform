"""`action-platform plugins options update` — the plain options of the organization's plugins on the platform the CLI is logged in to; a secret option is entered on the web, never here."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, YES, confirmed
from action_platform.remote.client import Remote

console = Console()

app = typer.Typer(
    help="The organization's plugins: their plain options.", no_args_is_help=True
)

options = typer.Typer(
    help="A plugin's options as Configure on its Connect card sets them; a secret is entered on the web.",
    no_args_is_help=True,
)


@options.command("update")
def update(
    plugin: str = typer.Argument(..., help="Plugin slug, e.g. dokploy or aws-lambda"),
    values: list[str] = typer.Argument(
        ..., help="KEY=VALUE, one per option; keys not named keep what they hold"
    ),
    organization: str | None = typer.Option(
        None,
        "--organization",
        help="Organization id or slug, for a token that spans every one",
    ),
    yes: bool = YES,
    dry_run: bool = DRY_RUN,
) -> None:
    """Set plain options of a plugin (needs connect.manage). A secret option such as registry_password is refused: enter it on the web. A dry run unless --yes."""
    chosen = _parsed(values)

    if not confirmed(yes, dry_run):
        console.print(f"would set {', '.join(sorted(chosen))} on {escape(plugin)}")
        console.print("dry run: run again with --yes to change it")

        return

    result = Remote.from_credentials().update_plugin_options(
        plugin, chosen, organization
    )
    typer.echo(result.model_dump_json(indent=2))


def _parsed(values: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}

    for item in values:
        key, separator, value = item.partition("=")

        if not separator or not key:
            raise typer.BadParameter(f"{item!r} is not KEY=VALUE")

        found[key] = value

    return found


app.add_typer(options, name="options")

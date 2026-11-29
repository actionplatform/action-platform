"""`action-platform connection …` — the organization's plugin connections on the platform the CLI is logged in to; JSON on stdout."""

from __future__ import annotations

import typer

from action_platform.remote.client import Remote

app = typer.Typer(
    help="Plugin connections of the organization: run their check.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """Plugin connections of the organization."""


@app.command("test")
def test(
    plugin: str = typer.Argument(..., help="Plugin slug, e.g. aws-lambda or dokploy"),
    organization: str | None = typer.Option(
        None,
        "--organization",
        help="Organization id or slug, for a token that spans every one",
    ),
) -> None:
    """Run the plugin connection's check now, as Test on its Connect card: status, detail and facts. Exits 1 unless it reads connected."""
    result = Remote.from_credentials().test_connection(plugin, organization)
    typer.echo(result.model_dump_json(indent=2))

    if result.status != "connected":
        raise typer.Exit(1)

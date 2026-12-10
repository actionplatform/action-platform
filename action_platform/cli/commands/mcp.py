"""`action-platform mcp` command."""

from __future__ import annotations

import typer

from action_platform.mcp.server import main as mcp_main


def run(
    http: bool = typer.Option(
        False, "--http", help="Serve over streamable HTTP instead of stdio"
    ),
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8765, "--port", help="Port for --http"),
    remote: bool = typer.Option(
        False,
        "--remote",
        help="Act on the hosted platform from `action-platform login`, not on local files",
    ),
    profile: list[str] = typer.Option(
        [],
        "--profile",
        help="Act on the platform this profile is logged in to (implies --remote); repeat to serve several, each tool then takes `profile`",
    ),
    admin: bool = typer.Option(
        False,
        "--admin",
        hidden=True,
        help="Also serve the platform internals kept for debugging: jobs and connections",
    ),
) -> None:
    """Run the embedded MCP server so AI agents can scaffold, deploy and operate projects."""
    argv = ["--http", "--host", host, "--port", str(port)] if http else []

    if remote:
        argv.append("--remote")

    for name in profile:
        argv.extend(["--profile", name])

    if admin:
        argv.append("--admin")

    mcp_main(argv)

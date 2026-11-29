"""MCP stdio handshake: start `python -m action_platform mcp`, initialize, list the tools."""

from __future__ import annotations

import sys
import tempfile

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def handshake() -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "action_platform", "mcp"],
        cwd=tempfile.gettempdir(),
    )

    with anyio.fail_after(120):
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                info = await session.initialize()
                tools = await session.list_tools()

    names = sorted(tool.name for tool in tools.tools)
    print(
        f"server {info.server_info.name} {info.server_info.version}: {len(names)} tools"
    )
    print("\n".join(names))

    if not names:
        sys.exit("the MCP server listed no tools")


if __name__ == "__main__":
    anyio.run(handshake)

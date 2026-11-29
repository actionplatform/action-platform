"""MCP (Model Context Protocol) server built on top of the platform core.

Serve it over stdio with any of::

    python -m action_platform mcp
    python -m action_platform.mcp
    action-platform-mcp
"""

from action_platform.mcp.server import build, main

__all__ = ["build", "main"]

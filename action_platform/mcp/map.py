"""The visual map of the MCP catalog: domains, flows, permissions and tools, rendered as a Markdown page."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from action_platform.mcp import catalog, guidance

PAGE = Path(__file__).resolve().parents[2] / "docs" / "reference_mcp_map.md"

INTRO = (
    "# MCP map\n\n"
    "A visual map of the remote MCP server, generated from the tool catalog `capabilities` answers. "
    "Do not edit it by hand: `python -m action_platform.mcp.map` rewrites it and a test fails when it is stale. "
    "Search a tool by name with the browser's find, or read the same data as JSON with `python -m action_platform.mcp.map --json`."
)


def _id(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text)


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _permissions(tools: Iterable[Any]) -> dict[str, list[str]]:
    return {
        tool.name: guidance.needed(tool.description)
        for tool in tools
        if not catalog.deprecated(tool.description)
    }


def domain_map(domains: list[dict[str, Any]]) -> str:
    lines = ["```mermaid", "flowchart LR", '    mcp(("MCP"))']

    for domain in domains:
        key = _id(domain["name"])
        lines.append(
            f'    mcp --> {key}["{domain["name"]}<br/>{len(domain["tools"])} tools"]'
        )

    lines.append("```")

    return "\n".join(lines)


def flows(names: set[str]) -> str:
    blocks = []

    for title, steps in catalog.FLOWS.items():
        kept = [step for step in steps if step in names]

        if len(kept) < 2:
            continue

        chain = " --> ".join(f'{_id(step)}["{step}"]' for step in kept)
        blocks.append(
            f"### {title.capitalize()}\n\n```mermaid\nflowchart LR\n    {chain}\n```"
        )

    return "\n\n".join(blocks)


def matrix(domains: list[dict[str, Any]], needs: dict[str, list[str]]) -> str:
    permissions = sorted({p for found in needs.values() for p in found})
    header = "| Domain | " + " | ".join(f"`{p}`" for p in permissions) + " |"
    rows = [header, "|---|" + "---|" * len(permissions)]

    for domain in domains:
        counts = [
            sum(1 for tool in domain["tools"] if p in needs.get(tool["name"], []))
            for p in permissions
        ]

        if not any(counts):
            continue

        rows.append(
            f"| {domain['name']} | "
            + " | ".join(str(n) if n else "" for n in counts)
            + " |"
        )

    return "\n".join(rows)


def tools_table(domain: dict[str, Any], needs: dict[str, list[str]]) -> str:
    rows = ["| Tool | Summary | Writes | Needs |", "|---|---|---|---|"]

    for tool in domain["tools"]:
        needed = ", ".join(f"`{p}`" for p in needs.get(tool["name"], []))
        writes = "yes" if tool["writes"] else "no"
        rows.append(
            f"| `{tool['name']}` | {_cell(tool['summary'])} | {writes} | {needed} |"
        )

    return "\n".join(rows)


def data(tools: list[Any]) -> dict[str, Any]:
    described = catalog.describe(tools)
    needs = _permissions(tools)

    for domain in described["domains"]:
        for tool in domain["tools"]:
            tool["needs"] = needs.get(tool["name"], [])

    return {"domains": described["domains"], "flows": catalog.FLOWS}


def render(tools: list[Any]) -> str:
    described = catalog.describe(tools)
    domains = described["domains"]
    needs = _permissions(tools)
    names = set(needs)
    sections = [
        INTRO,
        "## Domains\n\n" + domain_map(domains),
        "## Flows\n\n" + flows(names),
        "## Permissions\n\nTools per domain that need each permission the tool descriptions name.\n\n"
        + matrix(domains, needs),
        "## Tools",
    ]

    for domain in domains:
        sections.append(
            f"### {domain['name']}\n\n{domain['summary']}\n\n"
            + tools_table(domain, needs)
        )

    return "\n\n".join(sections) + "\n"


def build_tools() -> list[Any]:
    import asyncio

    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools import remote as remote_tools

    server = MCPServer("action-platform")
    remote_tools.register(server, None)
    catalog.register(server, None)

    return asyncio.run(server.list_tools())


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    tools = build_tools()

    if "--json" in args:
        print(json.dumps(data(tools), indent=2))

        return 0

    PAGE.write_text(render(tools), encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

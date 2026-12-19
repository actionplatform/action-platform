"""`action-platform agent-sessions tokens`: what recording agent sessions costs the model in tokens."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import typer
from mcp.server.mcpserver import MCPServer
from rich.console import Console

from action_platform.cli import session_hooks
from action_platform.mcp.tools.remote import agents, flow

console = Console()

CHARS_PER_TOKEN = 4
TOOL_MARK = "agent_sessions"
DAY_SECONDS = 86400


@dataclass
class Usage:
    calls: int = 0
    call_tokens: int = 0
    result_tokens: int = 0
    transcripts: int = 0

    @property
    def tokens(self) -> int:
        return self.call_tokens + self.result_tokens


def estimate(text: str) -> int:
    """Tokens in `text`, at four characters to a token: an estimate, not the model's count."""
    return -(-len(text) // CHARS_PER_TOKEN) if text else 0


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value

    if isinstance(value, list):
        return "".join(
            _text(part.get("text") if isinstance(part, dict) else part)
            for part in value
        )

    return json.dumps(value, ensure_ascii=False) if value is not None else ""


def _blocks(line: str) -> Iterator[dict[str, Any]]:
    try:
        entry = json.loads(line)
    except ValueError:
        return

    message = entry.get("message") if isinstance(entry, dict) else None
    content = message.get("content") if isinstance(message, dict) else None

    if not isinstance(content, list):
        return

    for block in content:
        if isinstance(block, dict):
            yield block


def scan(path: Path) -> Usage:
    """The session tool calls in one Claude Code transcript and the tokens they and their answers carry."""
    found = Usage()
    ours: set[str] = set()

    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            for block in _blocks(line):
                kind = block.get("type")

                if kind == "tool_use" and TOOL_MARK in str(block.get("name", "")):
                    ours.add(str(block.get("id", "")))
                    found.calls += 1
                    found.call_tokens += estimate(
                        str(block.get("name", "")) + _text(block.get("input"))
                    )

                if kind == "tool_result" and str(block.get("tool_use_id", "")) in ours:
                    found.result_tokens += estimate(_text(block.get("content")))

    return found


USAGE_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)


def transcript_usage(path: Path) -> dict[str, int]:
    """The tokens a Claude Code transcript's assistant messages report, summed by kind, counting each message once; zeros when the file cannot be read."""
    totals = dict.fromkeys(USAGE_FIELDS, 0)
    seen: set[str] = set()

    try:
        lines = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return totals

    with lines:
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue

            message = entry.get("message") if isinstance(entry, dict) else None
            usage = message.get("usage") if isinstance(message, dict) else None

            if not isinstance(usage, dict):
                continue

            key = str(message.get("id") or entry.get("uuid") or "")

            if key and key in seen:
                continue

            seen.add(key)

            for field in USAGE_FIELDS:
                value = usage.get(field)
                totals[field] += value if isinstance(value, int) else 0

    return totals


def transcripts(root: Path, days: int) -> list[Path]:
    cutoff = time.time() - days * DAY_SECONDS

    if not root.is_dir():
        return []

    return [p for p in root.rglob("*.jsonl") if p.stat().st_mtime >= cutoff]


def recorded(root: Path, days: int) -> Usage:
    total = Usage()

    for path in transcripts(root, days):
        total.transcripts += 1
        found = scan(path)
        total.calls += found.calls
        total.call_tokens += found.call_tokens
        total.result_tokens += found.result_tokens

    return total


def catalog() -> dict[str, int] | None:
    """The tokens the session tools and the `session_id` parameter add to every conversation that loads the platform's MCP tools."""

    async def measure() -> dict[str, int]:
        sessions = MCPServer("sessions")
        agents.register(sessions, None)
        flows = MCPServer("flow")
        flow.register(flows, None)
        own = await sessions.list_tools()
        others = await flows.list_tools()
        tools = sum(
            estimate(json.dumps([t.name, t.description, t.input_schema], default=str))
            for t in own
        )
        param = sum(
            estimate(
                json.dumps(
                    t.input_schema.get("properties", {}).get("session_id"), default=str
                )
            )
            for t in others
            if "session_id" in t.input_schema.get("properties", {})
        )

        return {
            "session_tools": len(own),
            "tools_tokens": tools,
            "parameter_tokens": param,
        }

    try:
        return asyncio.run(measure())
    except (RuntimeError, AttributeError, TypeError, ValueError):
        return None


app = typer.Typer(
    help="Estimate the tokens agent sessions cost.", invoke_without_command=True
)


@app.callback()
def tokens(
    days: int = typer.Option(
        7,
        "--days",
        min=1,
        help="Look at Claude Code transcripts changed in the last N days",
    ),
    projects: Path = typer.Option(
        None,
        "--projects",
        help="Claude Code transcripts folder; default: <claude config>/projects",
    ),
    as_json: bool = typer.Option(False, "--json", help="Print the answer as JSON"),
) -> None:
    """Estimate the tokens agent sessions cost: the fixed weight of the session tools in every conversation, and what the session tool calls spent in your recent transcripts. The hooks that record sessions run as shell commands and add no tokens."""
    root = projects or session_hooks.claude_dir() / "projects"
    spent = recorded(root, days)
    fixed = catalog()
    answer = {
        "estimate": f"{CHARS_PER_TOKEN} characters per token",
        "hooks_tokens": 0,
        "per_conversation": fixed,
        "recent": {"days": days, **asdict(spent), "tokens": spent.tokens},
    }

    if as_json:
        typer.echo(json.dumps(answer, indent=2))

        return

    console.print(
        "[bold]Agent sessions: token cost[/bold] (estimate, 4 characters per token)"
    )
    console.print(
        "hooks that record sessions: 0 tokens (shell commands, nothing reaches the model)"
    )

    if fixed is None:
        console.print(
            "per conversation: unavailable (the MCP package is not installed)"
        )
    else:
        per = fixed["tools_tokens"] + fixed["parameter_tokens"]
        console.print(
            f"per conversation with the platform MCP tools: ~{per} tokens "
            f"({fixed['session_tools']} session tools ~{fixed['tools_tokens']}, "
            f"session_id parameters ~{fixed['parameter_tokens']})"
        )

    console.print(
        f"last {days} days, {spent.transcripts} transcripts: {spent.calls} session tool calls, "
        f"~{spent.tokens} tokens ({spent.call_tokens} in calls, {spent.result_tokens} in answers)"
    )

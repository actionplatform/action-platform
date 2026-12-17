"""`action-platform agent-sessions hook start|stop`: commands for a coding agent's session hooks; they open and close a session on their own and never fail the agent."""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import typer

from action_platform.cli.commands.agents import _target

app = typer.Typer(
    help="Session hooks of a coding agent: `start` opens a session, `stop` closes it. Always exit 0, so a hook never blocks the agent.",
    no_args_is_help=True,
)

PROVIDER = "claude-code"
STATE = Path.home() / ".cache" / "action-platform" / "agent-sessions"
ISSUE_IN_BRANCH = re.compile(r"^[a-z]+/(\d+)")
SAFE = re.compile(r"[^A-Za-z0-9._-]")


def _payload() -> dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}

    try:
        found = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}

    return found if isinstance(found, dict) else {}


def _state_file(payload: dict[str, Any]) -> Path | None:
    key = SAFE.sub("", str(payload.get("session_id") or ""))

    return STATE / key if key else None


def _branch(cwd: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None

    return out if out and out != "HEAD" else None


def title_of(branch: str | None, issue: str | None) -> str:
    if branch and issue:
        return f"#{issue} {branch}"

    return branch or "coding session"


def _start(payload: dict[str, Any], app_: str | None) -> None:
    state = _state_file(payload)

    if state is None or state.exists():
        return

    cwd = Path(str(payload.get("cwd") or Path.cwd()))
    branch = _branch(cwd)
    match = ISSUE_IN_BRANCH.match(branch or "")
    issue = match.group(1) if match else None

    with contextlib.chdir(cwd):
        remote, project_id, app_id, org = _target(app_)

    body = {
        k: v
        for k, v in (
            ("provider", PROVIDER),
            ("title", title_of(branch, issue)),
            ("model", payload.get("model")),
            ("issue", issue),
            ("branch", branch),
        )
        if isinstance(v, str) and v
    }
    made = remote.create_agent_session(project_id, app_id, body, org)
    STATE.mkdir(parents=True, exist_ok=True)
    state.write_text(
        json.dumps({"session": made.id, "app": app_, "cwd": str(cwd)}),
        encoding="utf-8",
    )


def _stop(payload: dict[str, Any], status: str) -> None:
    state = _state_file(payload)

    if state is None or not state.exists():
        return

    kept = json.loads(state.read_text(encoding="utf-8"))

    with contextlib.chdir(kept.get("cwd") or Path.cwd()):
        remote, project_id, app_id, org = _target(kept.get("app"))

    remote.close_agent_session(
        project_id, app_id, kept["session"], {"status": status}, org
    )
    state.unlink()


@app.command("start")
def start(
    app_: str | None = typer.Option(
        None, "--app", help="App id or name; default: this repository's app"
    ),
) -> None:
    """Open a session for the agent's run on this repository's app; reads the hook's JSON on stdin."""
    with contextlib.suppress(Exception):
        _start(_payload(), app_)


@app.command("stop")
def stop(
    status: str = typer.Option("done", "--status", help="done, cancelled or failed"),
) -> None:
    """Close the session `start` opened for this agent run; reads the hook's JSON on stdin."""
    with contextlib.suppress(Exception):
        _stop(_payload(), status)

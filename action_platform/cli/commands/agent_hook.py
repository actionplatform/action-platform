"""`action-platform agent-sessions hook start|stop`: commands for a coding agent's session hooks; they open and close a session on their own and never fail the agent."""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import typer

from action_platform.cli import agent_spool, session_hooks
from action_platform.cli.commands.agents import _target

app = typer.Typer(
    help="Session hooks of a coding agent: `start` opens a session, `stop` closes it, on the repository's app or else on the organization; offline they spool to disk and a later run sends them. Always exit 0, so a hook never blocks the agent.",
    no_args_is_help=True,
)

PROVIDER = "claude-code"
STATE = agent_spool.ROOT
BUDGET_SECONDS = 8.0
FLUSH_SECONDS = 4.0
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


def _key(payload: dict[str, Any]) -> str:
    return SAFE.sub("", str(payload.get("session_id") or ""))


def _git(cwd: Path, *args: str) -> str | None:
    if not cwd.is_dir():
        return None

    try:
        out = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None

    return out or None


def _branch(cwd: Path) -> str | None:
    out = _git(cwd, "rev-parse", "--abbrev-ref", "HEAD")

    return out if out and out != "HEAD" else None


def _repository(cwd: Path) -> str | None:
    return _git(cwd, "remote", "get-url", "origin")


def title_of(branch: str | None, issue: str | None, folder: str | None = None) -> str:
    if branch and issue:
        return f"#{issue} {branch}"

    if branch and folder:
        return f"{folder} {branch}"

    return branch or folder or "coding session"


def _within(work: Any) -> None:
    """Run `work` for at most the hook's budget; whatever it does not finish stays spooled."""
    worker = threading.Thread(target=lambda: _quiet(work), daemon=True)
    worker.start()
    worker.join(BUDGET_SECONDS)


def _quiet(work: Any) -> None:
    with contextlib.suppress(Exception):
        work()


def _record(payload: dict[str, Any], key: str) -> dict[str, Any]:
    cwd = Path(str(payload.get("cwd") or Path.cwd()))
    branch = _branch(cwd)
    match = ISSUE_IN_BRANCH.match(branch or "")
    issue = match.group(1) if match else None

    return {
        "session_id": key,
        "cwd": str(cwd),
        "provider": PROVIDER,
        "title": title_of(branch, issue, cwd.name or None),
        "model": payload.get("model"),
        "issue": issue,
        "branch": branch,
        "repository": _repository(cwd),
        "started_at": agent_spool.stamp(),
    }


def _flush(skip: str | None) -> None:
    with contextlib.suppress(Exception):
        agent_spool.flush(STATE, time.monotonic() + FLUSH_SECONDS, skip)


def _start(payload: dict[str, Any], app_: str | None = None) -> None:
    key = _key(payload)

    if session_hooks.disabled():
        return

    if not key:
        _flush(None)

        return

    state = STATE / key
    STATE.mkdir(parents=True, exist_ok=True)

    try:
        state.touch(exist_ok=False)
    except FileExistsError:
        _flush(key)

        return

    spooled = agent_spool.spool_file(key)
    agent_spool.write(spooled, {**_record(payload, key), "app": app_})
    _flush(key)
    agent_spool.replay(spooled, state)


def _legacy_close(kept: dict[str, Any], status: str) -> None:
    cwd = Path(kept.get("cwd") or Path.cwd())

    with contextlib.chdir(cwd if cwd.is_dir() else Path.cwd()):
        remote, project_id, app_id, org = _target(kept.get("app"))

    remote.close_agent_session(
        project_id, app_id, kept["session"], {"status": status}, org
    )


def _stop(payload: dict[str, Any], status: str) -> None:
    key = _key(payload)

    if session_hooks.disabled():
        return

    if not key:
        _flush(None)

        return

    state = STATE / key
    spooled = agent_spool.spool_file(key)
    ended = {"status": status, "closed_at": agent_spool.stamp()}
    record = agent_spool.read(spooled) if spooled.exists() else {}
    kept = agent_spool.read(state) if state.exists() else {}

    if record and not record.get("closed_at"):
        agent_spool.write(spooled, {**record, **ended})
    elif not record and kept.get("session") and "profile" in kept:
        agent_spool.write(spooled, {"place": kept, **ended})
    elif not record and kept.get("session"):
        _legacy_close(kept, status)
        state.unlink(missing_ok=True)

        return
    elif not record:
        state.unlink(missing_ok=True)
        _flush(key)

        return

    _flush(key)
    agent_spool.replay(spooled, state)


@app.command("start")
def start(
    app_: str | None = typer.Option(
        None, "--app", help="App id or name; default: this repository's app"
    ),
) -> None:
    """Open a session for the agent's run: on this repository's app under any logged-in profile, else on the organization, else spooled; reads the hook's JSON on stdin."""
    payload = _payload()
    _within(lambda: _start(payload, app_))


@app.command("stop")
def stop(
    status: str = typer.Option("done", "--status", help="done, cancelled or failed"),
) -> None:
    """Close the session `start` opened for this agent run, or spool its end; reads the hook's JSON on stdin."""
    payload = _payload()
    _within(lambda: _stop(payload, status))


@app.command("flush")
def flush() -> None:
    """Send the sessions spooled while offline or logged out, with their real times."""
    sent = agent_spool.flush(STATE, time.monotonic() + 60)
    typer.echo(f"sent: {sent}")


@app.command("install")
def install() -> None:
    """Add the start and stop hooks to Claude Code's user settings and undo an earlier opt-out."""
    session_hooks.opt_in()
    changed = session_hooks.install()
    where = session_hooks.settings_path()
    typer.echo(f"{'added' if changed else 'already in'}: {where}")


@app.command("uninstall")
def uninstall() -> None:
    """Remove only our hooks from Claude Code's user settings and stop adding them on upgrade."""
    session_hooks.opt_out()
    changed = session_hooks.uninstall()
    where = session_hooks.settings_path()
    typer.echo(f"{'removed from' if changed else 'not in'}: {where}")


@app.command("status")
def status() -> None:
    """Whether the hooks are in Claude Code's user settings, come with the plugin, or are opted out."""
    found = session_hooks.status()
    typer.echo(f"settings: {found.settings}")
    typer.echo(f"installed: {'yes' if found.installed else 'no'}")
    typer.echo(f"plugin: {'yes' if found.plugin else 'no'}")
    typer.echo(f"opted out: {'yes' if found.opted_out or found.env_opt_out else 'no'}")

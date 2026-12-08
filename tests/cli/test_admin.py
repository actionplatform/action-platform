"""`action-platform admin …` holds the platform internals; `jobs` and `connection` stay as hidden aliases."""

from __future__ import annotations

import json
import re

import pytest
from rich.console import Console
from typer.testing import CliRunner

from action_platform.cli.commands import deploy as deploy_cmd, merge as merge_cmd
from action_platform.cli.setup import app
from action_platform.remote import client
from action_platform.remote.schemas import (
    ConnectionResult,
    Job,
    JobLogs,
    JobQueued,
    NameMove,
)

ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Platform:
    def __init__(self, status: str = "connected") -> None:
        self.status = status
        self.calls: list[tuple] = []

    def job(self, id):
        self.calls.append(("job", id))

        return Job(id=id, kind="deploy", status="done")

    def job_logs(self, id, after=0):
        self.calls.append(("logs", id))

        return JobLogs(
            lines=[{"seq": 1, "at": "t", "line": "built"}],
            next=2,
            status="done",
            finished=True,
        )

    def test_connection(self, plugin, organization=None):
        self.calls.append(("test", plugin, organization))

        return ConnectionResult(plugin=plugin, status=self.status)


@pytest.fixture
def platform(monkeypatch):
    found = Platform()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


def run(*args: str):
    return CliRunner(mix_stderr=False).invoke(app, list(args))


def hidden(kind: str, name: str) -> bool:
    pool = app.registered_groups if kind == "group" else app.registered_commands

    return [
        item.hidden for item in pool if (item.name or item.callback.__name__) == name
    ] == [True]


@pytest.mark.parametrize("name", ["admin", "jobs", "connection"])
def test_the_internal_groups_are_hidden(name):
    assert hidden("group", name)


def test_the_logs_alias_is_hidden():
    assert hidden("command", "logs")


def test_the_public_help_lists_no_internal_group():
    listed = ANSI.sub("", run("--help").stdout)

    for name in ("admin", "jobs", "connection"):
        assert f"│ {name} " not in listed


def test_admin_jobs_status_prints_the_job(platform):
    result = run("admin", "jobs", "status", "j1")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["status"] == "done"
    assert result.stderr == ""
    assert platform.calls == [("job", "j1")]


def test_admin_jobs_logs_prints_the_lines(platform):
    result = run("admin", "jobs", "logs", "j1")

    assert result.exit_code == 0
    assert "built" in result.stdout
    assert platform.calls == [("logs", "j1")]


def test_admin_connection_test_prints_the_result(platform):
    result = run("admin", "connection", "test", "dokploy")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["status"] == "connected"
    assert platform.calls == [("test", "dokploy", None)]


def test_admin_connection_test_fails_unless_connected(platform):
    platform.status = "error"

    assert run("admin", "connection", "test", "dokploy").exit_code == 1


def test_the_jobs_alias_works_and_names_admin_jobs(platform):
    result = run("jobs", "logs", "j1")

    assert result.exit_code == 0
    assert "built" in result.stdout
    assert "`jobs` is now `admin jobs`" in result.stderr


def test_the_connection_alias_works_and_names_admin_connection(platform):
    result = run("connection", "test", "dokploy")

    assert result.exit_code == 0
    assert "`connection` is now `admin connection`" in result.stderr
    assert platform.calls == [("test", "dokploy", None)]


def test_the_logs_alias_points_to_admin_jobs_logs(platform):
    result = run("logs", "j1")

    assert "built" in result.stdout
    assert "`logs` is now `admin jobs logs`" in result.stderr


def test_a_queued_merge_points_to_admin_jobs_logs(monkeypatch):
    console = Console(record=True, width=200)
    monkeypatch.setattr(merge_cmd, "console", console)

    merge_cmd._report(7, JobQueued(job="j7", poll="x", status="queued"))
    text = console.export_text()

    assert "action-platform admin jobs logs j7 --follow" in text
    assert "action-platform jobs logs" not in text


def test_a_queued_name_migration_points_to_admin_jobs_logs(monkeypatch):
    console = Console(record=True, width=200)
    monkeypatch.setattr(deploy_cmd, "console", console)
    move = NameMove(
        scope="prod",
        old_prefix="a",
        new_prefix="b",
        targets=[],
        dry_run=False,
        job="j8",
        status="queued",
    )

    deploy_cmd._print_move(move)
    text = console.export_text()

    assert "action-platform admin jobs logs j8 --follow" in text
    assert "action-platform jobs logs" not in text


def test_the_internal_mcp_tools_say_so_and_stay_registered():
    from action_platform.mcp.tools.remote import connections, jobs

    seen: dict[str, str] = {}

    class Mcp:
        def tool(self, *args, **kwargs):
            def register(fn):
                seen[fn.__name__] = fn.__doc__ or ""

                return fn

            return register

    for module in (jobs, connections):
        module.register(Mcp(), None)

    assert set(seen) == {
        "job_status",
        "job_logs",
        "test_connection",
        "connection_fix_prompt",
    }
    assert all(doc.startswith("Internal: ") for doc in seen.values())

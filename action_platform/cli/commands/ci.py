"""`action-platform ci …` — the runs, logs and queue of a CI server a plugin brings, through the CIRunner contract; JSON on stdout, the log as text."""

from __future__ import annotations

import json
import time
from typing import Any

import typer

from action_platform.mcp.tools.remote.ci import run_log
from action_platform.mcp.tools.remote.common import app_in_project, org_of
from action_platform.plugins import ci
from action_platform.remote.client import Remote

app = typer.Typer(
    help="A CI server's runs, logs and queue; for an app on the platform, its pipelines, checks and run logs.",
    no_args_is_help=True,
)

Kind = typer.Option(
    "", "--kind", help="The CI server; the only one installed when empty"
)
FOLLOW_SECONDS = 2


def _print(value: Any) -> None:
    typer.echo(json.dumps(value, indent=2))


@app.command("runs")
def runs(
    job: str,
    limit: int = typer.Option(20, help="How many, newest first"),
    kind: str = Kind,
) -> None:
    """The latest runs of a job."""
    _print(ci.runs(ci.runner(kind), job, limit))


@app.command("run")
def run(
    job: str,
    number: int = typer.Argument(0, help="Run number; the latest when 0"),
    kind: str = Kind,
) -> None:
    """One run with its parameters, causes and changes."""
    _print(ci.run(ci.runner(kind), job, number))


@app.command("log")
def log(
    job: str,
    number: int,
    start: int = typer.Option(0, help="Offset to read from"),
    node: str = typer.Option("", help="One stage or step by id"),
    follow: bool = typer.Option(
        False, "--follow", "-f", help="Keep reading while the run writes"
    ),
    kind: str = Kind,
) -> None:
    """A run's log, or one stage's, window by window with secrets masked; --follow tails it until the run ends."""
    runner = ci.runner(kind)

    while True:
        chunk = ci.log(runner, job, number, start, node)
        typer.echo(chunk["text"], nl=False)
        start = chunk["next_start"]

        if chunk["more"] and chunk["text"]:
            continue

        if not (follow and chunk["more"]):
            return

        time.sleep(FOLLOW_SECONDS)


@app.command("queue")
def queue(kind: str = Kind) -> None:
    """What waits in the queue and why."""
    _print(ci.queue(ci.runner(kind)))


AppArgument = typer.Argument(..., help="App id from the platform's app list")


@app.command("pipelines")
def pipelines(
    id: str = AppArgument,
    status: str = typer.Option("", help="Only runs with this status, e.g. failure"),
    limit: int = typer.Option(20, help="How many, newest first"),
    job: str = typer.Option("", help="One job or workflow; every one when empty"),
) -> None:
    """An app's runs read live from its CI (GitHub Actions, GitLab CI, Jenkins), through the platform the CLI is logged in to."""
    remote = Remote.from_credentials()
    project, row = app_in_project(remote, id)
    found = remote.ci_pipelines(
        project.id, row.id, job or None, status or None, limit, org_of(project)
    )
    typer.echo(found.model_dump_json(indent=2, exclude_none=True))


@app.command("checks")
def checks(
    id: str = AppArgument,
    ref: str = typer.Option(
        "",
        help="A branch, a commit sha or a pull request number; the default branch when empty",
    ),
) -> None:
    """The checks of a branch, commit or pull request, with the run and job whose log `run-log` reads."""
    remote = Remote.from_credentials()
    project, row = app_in_project(remote, id)
    found = remote.ci_checks(project.id, row.id, ref or None, org_of(project))
    typer.echo(found.model_dump_json(indent=2, exclude_none=True))


@app.command("run-log")
def run_log_command(
    id: str = AppArgument,
    number: int = typer.Argument(0, help="Run number; the latest failed run when 0"),
    job: str = typer.Option("", help="The job the run belongs to"),
    node: str = typer.Option("", help="One job or stage of the run, by id"),
    start: int = typer.Option(0, help="Offset to read from"),
) -> None:
    """A run's log from the app's CI, one window with secrets masked; --start resumes where the last window ended."""
    chunk = run_log(
        Remote.from_credentials(), id, number or None, job, start, node or None
    )
    typer.echo(chunk.text, nl=False)

    if chunk.more:
        typer.echo(f"\n[more: --start {chunk.next_start}]", err=True)

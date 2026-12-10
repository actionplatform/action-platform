"""`action-platform pipelines <verb>` — the pipelines of an app's CI, their runs, logs and queue, whichever CI server the platform resolves from the app."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

import typer
from rich.console import Console
from rich.markup import escape

from action_platform.cli.apply import DRY_RUN, confirmed
from action_platform.cli.commands import deploy as deploy_cmd
from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import Status, status_of
from action_platform.mcp.tools.remote.ci import (
    latest_failed,
    pipeline_queue,
    pipeline_run,
    run_log,
)
from action_platform.mcp.tools.remote.common import org_of
from action_platform.plugins import ci
from action_platform.remote.client import Remote
from action_platform.remote.credentials import load
from action_platform.remote.schemas import AppRef, ProjectRow

console = Console()

app = typer.Typer(
    help="Pipelines of an app's CI: list them, read their runs, logs and queue, start one, stop a run or run it again. The CI server is resolved from the app; there is nothing to choose.",
    invoke_without_command=True,
)

PIPELINE = typer.Option(
    "", "--pipeline", help="One pipeline from `pipelines list`; every one when empty"
)
RUN = typer.Argument(0, help="A run number from `pipelines runs`; 0 is the latest")
FOLLOW_SECONDS = 2
WIRE = {"failed": "failure", "succeeded": "success"}

Platform = tuple[Remote, ProjectRow, AppRef]


@app.callback()
def main(ctx: typer.Context, app_: str | None = deploy_cmd.APP) -> None:
    """The pipelines of the app on the platform."""
    if ctx.invoked_subcommand is None:
        listing(app_)


def _platform(app_: str | None) -> Platform | None:
    """The app on the platform the CLI is logged in to; None when it is not logged in and no app was named, so the CI server this machine is set up for answers."""
    if app_ is None and load() is None:
        return None

    return deploy_cmd._remote_app(app_)


def _needs_platform(what: str) -> ActionPlatformError:
    return ActionPlatformError(
        f"{what} reads an app's CI through the platform: `action-platform login`"
    )


def _named(pipeline: str) -> str:
    if not pipeline:
        raise typer.BadParameter(
            "name the pipeline with --pipeline, or log in to read the app's pipelines"
        )

    return pipeline


def _print(value: Any) -> None:
    typer.echo(json.dumps(value, indent=2))


def _wire(status: str) -> str | None:
    return WIRE.get(status, status) or None


def _lifecycle(word: str) -> Status | None:
    found = status_of(word)

    if found:
        return found

    try:
        return Status(word)
    except ValueError:
        return None


def _same(wanted: str, word: str) -> bool:
    return word == wanted or (
        _lifecycle(word) is not None and _lifecycle(word) == _lifecycle(wanted)
    )


def listing(app_: str | None = deploy_cmd.APP) -> None:
    """The app's pipelines as the platform knows them from its CI: name, kind and label. Platform only: it needs `action-platform login`, and --app names another app."""
    found = _platform(app_)

    if found is None:
        raise _needs_platform("`pipelines list`")

    remote, project, row = found
    answer = remote.ci_pipelines(project.id, row.id, None, None, 1, org_of(project))

    for job in answer.jobs:
        console.print(f"{escape(job.name)}  {escape(job.kind)}  {escape(job.label)}")

    for failure in answer.errors:
        console.print(
            f"[yellow]{escape(failure.job)}: {escape(failure.error)}[/yellow]"
        )


def runs(
    status: str = typer.Option(
        "", "--status", help="Only runs with this status: failed, succeeded, queued..."
    ),
    pipeline: str = PIPELINE,
    limit: int = typer.Option(20, "--limit", help="How many, newest first"),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """The latest runs of the app's pipelines, newest first, as JSON. Without a platform login, --pipeline names the pipeline of the CI server this machine is set up for."""
    found = _platform(app_)

    if found is None:
        listed = ci.runs(ci.automatic(), _named(pipeline), limit)
        _print([r for r in listed if not status or _same(status, r["status"])])

        return

    remote, project, row = found
    answer = remote.ci_pipelines(
        project.id, row.id, pipeline or None, _wire(status), limit, org_of(project)
    )
    typer.echo(answer.model_dump_json(indent=2, exclude_none=True))


def get(
    number: int = RUN,
    pipeline: str = PIPELINE,
    app_: str | None = deploy_cmd.APP,
) -> None:
    """One run as JSON: status, parameters, causes and changes; with the platform also its stages and why it waits. The latest run when no number is given."""
    found = _platform(app_)

    if found is None:
        _print(ci.run(ci.automatic(), _named(pipeline), number))

        return

    answer = pipeline_run(found[0], found[2].registry_id, number or None, pipeline)
    typer.echo(answer.model_dump_json(indent=2, exclude_none=True))


def run(
    ref: str = typer.Argument(..., help="Branch or tag to build"),
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Start the app's pipeline on a branch or tag; whatever it does, tests or a deploy, runs. A dry run unless --yes. Platform only: it needs `action-platform login`."""
    yes = confirmed(yes, dry_run)
    found = _platform(app_)

    if found is None:
        raise _needs_platform("`pipelines run`")

    remote, project, row = found

    if not yes:
        console.print(
            f"dry run: would start the pipeline of {escape(row.name)} on {escape(ref)}"
        )
        console.print("run again with --yes to start it")

        return

    started = remote.run_ci(project.id, row.id, ref, org_of(project))
    console.print(
        f"started  {escape(started.ref)}  {escape(started.url or '')}".rstrip()
    )


def _act(
    verb: str,
    number: int,
    pipeline: str,
    yes: bool,
    app_: str | None,
) -> None:
    found = _platform(app_)

    if found is None:
        raise _needs_platform(f"`pipelines {verb}`")

    remote, project, row = found

    if not yes:
        console.print(f"dry run: would {verb} run {number} of {escape(row.name)}")
        console.print("run again with --yes to do it")

        return

    done = getattr(remote, f"{verb}_ci_run")(
        project.id, row.id, number, pipeline, org_of(project)
    )
    console.print(f"{done.action}  {done.number}  {escape(done.url or '')}".rstrip())


def cancel(
    number: int = typer.Argument(..., help="A run number from `pipelines runs`"),
    pipeline: str = PIPELINE,
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Ask the app's CI to stop a run. A dry run unless --yes. Platform only: it needs `action-platform login`."""
    _act(
        "cancel",
        number,
        pipeline,
        confirmed(yes, dry_run),
        app_,
    )


def retry(
    number: int = typer.Argument(..., help="A run number from `pipelines runs`"),
    pipeline: str = PIPELINE,
    yes: bool = deploy_cmd.YES,
    app_: str | None = deploy_cmd.APP,
    dry_run: bool = DRY_RUN,
) -> None:
    """Run a pipeline run again; whatever the pipeline does, tests or a deploy, runs again. A dry run unless --yes. Platform only: it needs `action-platform login`."""
    _act(
        "retry",
        number,
        pipeline,
        confirmed(yes, dry_run),
        app_,
    )


def checks(
    ref: str = typer.Option(
        "",
        "--ref",
        help="A branch, a commit sha or a pull request number; the default branch when empty",
    ),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """The checks of a branch, commit or pull request as JSON, with the run and pipeline whose log `pipelines logs` reads, the time a queued or running check has waited and `problems`, the checks that are queued, running or failed. Platform only: it needs `action-platform login`."""
    found = _platform(app_)

    if found is None:
        raise _needs_platform("`pipelines checks`")

    remote, project, row = found
    answer = remote.ci_checks(project.id, row.id, ref or None, org_of(project))
    typer.echo(answer.model_dump_json(indent=2, exclude_none=True))


def logs(
    number: int = RUN,
    pipeline: str = PIPELINE,
    node: str = typer.Option("", "--node", help="One stage or step by id"),
    start: int = typer.Option(0, "--start", help="Offset to read from"),
    tail: bool = typer.Option(
        False, "--tail", help="Read only the end of the log, then stop or --follow on"
    ),
    limit: int = typer.Option(
        0, "--limit", min=0, help="At most this many bytes per window; 0 is the default"
    ),
    follow: bool = typer.Option(
        False, "--follow", "-f", help="Keep reading while the run writes"
    ),
    app_: str | None = deploy_cmd.APP,
) -> None:
    """A run's log, window by window with secrets masked; --tail reads its end, --follow keeps reading until the run ends. With the platform and no number, the latest failed run's."""
    found = _platform(app_)

    if found is None:
        local = ci.automatic()
        named = _named(pipeline)

        if number <= 0:
            raise typer.BadParameter("name the run number")

        def read_local(at: int, end: bool) -> tuple[str, int, bool]:
            chunk = ci.log(local, named, number, at, node, limit or None, end)

            return chunk["text"], chunk["next_start"], chunk["more"]

        _stream(read_local, start, follow, tail)

        return

    remote, _, row = found
    wanted, named = number or None, pipeline

    if wanted is None:
        wanted, named = latest_failed(remote, row.registry_id, pipeline, "read")

    def read_remote(at: int, end: bool) -> tuple[str, int, bool]:
        chunk = run_log(
            remote, row.registry_id, wanted, named, at, node or None, end, limit or None
        )

        return chunk.text, chunk.next_start, chunk.more

    _stream(read_remote, start, follow, tail)


def _stream(
    read: Callable[[int, bool], tuple[str, int, bool]],
    start: int,
    follow: bool,
    tail: bool = False,
) -> None:
    while True:
        text, start, more = read(start, tail)
        typer.echo(text, nl=False)

        if tail and not follow:
            return

        tail = False

        if more and text:
            continue

        if not (follow and more):
            if more:
                typer.echo(f"\n[more: --start {start}]", err=True)

            return

        time.sleep(FOLLOW_SECONDS)


def queue(app_: str | None = deploy_cmd.APP) -> None:
    """What waits in the CI server's queue and why, as JSON; with the platform also the executors, other apps' jobs left anonymous."""
    found = _platform(app_)

    if found is None:
        _print(ci.queue(ci.automatic()))

        return

    answer = pipeline_queue(found[0], found[2].registry_id)
    typer.echo(answer.model_dump_json(indent=2, exclude_none=True))


app.command("list")(listing)
app.command("get")(get)
app.command("runs")(runs)
app.command("run")(run)
app.command("cancel")(cancel)
app.command("retry")(retry)
app.command("logs")(logs)
app.command("queue")(queue)
app.command("checks")(checks)

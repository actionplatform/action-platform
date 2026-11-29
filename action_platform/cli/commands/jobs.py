"""`action-platform jobs status | logs` — the jobs the hosted platform's worker runs."""

from __future__ import annotations

import time

import typer
from rich.console import Console

from action_platform.remote.client import Remote

app = typer.Typer(
    help="Jobs the platform's worker runs: where one stands and what it wrote.",
    no_args_is_help=True,
)
console = Console()


@app.command("status")
def status(
    job: str = typer.Argument(..., help="The job id the platform answered with"),
) -> None:
    """Where a job stands: queued, running, done or failed, with its result or error once it finished."""
    typer.echo(Remote.from_credentials().job(job).model_dump_json(indent=2))


@app.command("logs")
def logs(
    job: str = typer.Argument(..., help="The job id the platform answered with"),
    follow: bool = typer.Option(
        False, "--follow", "-f", help="Keep printing until the job finishes"
    ),
) -> None:
    """What the worker wrote while running a job — a deploy, a release, a readiness check — on the hosted platform."""
    remote = Remote.from_credentials()
    after = 0

    while True:
        page = remote.job_logs(job, after=after)

        for row in page.lines:
            console.print(row.line, highlight=False, markup=False)

        after = page.next

        if page.finished or not follow:
            if follow or page.finished:
                console.print(f"[dim]job {page.status}[/dim]")

            return

        time.sleep(1.5)

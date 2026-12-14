"""The CI an app's pipeline runs on: the organization's CI servers, the app's link to a job, its runs, starting, stopping and rerunning one and the brief to fix a failed one."""

from __future__ import annotations

import os
import re
from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, OrgId, app_in_project, org_of
from action_platform.remote.client import Remote

ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
CiHostId = Annotated[str, Field(description="CI server id from list_ci_hosts")]
RunNumber = Annotated[
    int, Field(ge=1, description="The run's number from pipelines_runs")
]
RunJob = Annotated[
    str,
    Field(description="The job the run belongs to; empty is the app's linked job"),
]


def token_from(variable: str) -> str:
    if not ENV_NAME.match(variable):
        raise ActionPlatformError(f"{variable!r} is not an environment variable name")

    token = os.environ.get(variable, "").strip()

    if not token:
        raise ActionPlatformError(
            f"{variable} is not set where this MCP server runs: export it and restart the server"
        )

    return token


def latest_failed(remote: Remote, id: str, job: str, to: str) -> tuple[int, str]:
    """The number and pipeline of the app's latest failed run; an error says there is none `to` read or fix."""
    project, app = app_in_project(remote, id)
    failed = remote.ci_pipelines(
        project.id, app.id, job or None, "failure", 1, org_of(project)
    ).runs

    if not failed:
        raise ActionPlatformError(f"the app's CI has no failed run to {to}")

    return failed[0].number, failed[0].job


def run_log(
    remote: Remote,
    id: str,
    number: int | None = None,
    job: str = "",
    start: int = 0,
    node: str | None = None,
    tail: bool = False,
    limit: int | None = None,
) -> schemas.CiLogChunk:
    """One window of a run's log, or its end with `tail`; the latest failed run's when `number` is None."""
    project, app = app_in_project(remote, id)
    organization = org_of(project)

    if number is None:
        number, job = latest_failed(remote, id, job, "read")

    return remote.ci_log(
        project.id, app.id, number, job, start, node, organization, tail, limit
    )


def pipeline_run(
    remote: Remote, id: str, number: int | None = None, job: str = ""
) -> schemas.CiRunDetail:
    """One run's status, stages and why it waits; the latest run of `job` when `number` is None."""
    project, app = app_in_project(remote, id)
    organization = org_of(project)

    if number is None:
        latest = remote.ci_pipelines(
            project.id, app.id, job or None, None, 1, organization
        ).runs

        if not latest:
            raise ActionPlatformError("the app's CI has no run to read")

        number, job = latest[0].number, latest[0].job

    return remote.ci_run(project.id, app.id, number, job, organization)


def pipeline_queue(remote: Remote, id: str) -> schemas.CiHostActivity:
    """The queue and executors of the CI server the app is linked to."""
    project, app = app_in_project(remote, id)

    return remote.ci_queue(project.id, app.id, org_of(project))


def failed_run(
    remote: Remote, id: str, number: int | None = None, job: str = ""
) -> str:
    """The fix brief of one failed run; the latest failed run's when `number` is None."""
    project, app = app_in_project(remote, id)
    organization = org_of(project)

    if number is None:
        number, job = latest_failed(remote, id, job, "fix")

    return remote.ci_fix_prompt(project.id, app.id, number, job, organization)


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("pipelines", "list"), aliases=(), annotations=READ_ONLY)
    def pipelines_list(id: AppId) -> list[schemas.CiJob]:
        """The pipelines of the app as the platform knows them from its CI (GitHub Actions workflows, GitLab CI, Jenkins jobs): name, kind and label. The CI server is resolved from the app; nothing to choose."""
        project, app = app_in_project(remote, id)

        return remote.ci_pipelines(
            project.id, app.id, None, None, 1, org_of(project)
        ).jobs

    @tool(mcp, operation("pipelines", "runs"), aliases=(), annotations=READ_ONLY)
    def pipelines_runs(
        id: AppId,
        status: Annotated[
            str | None,
            Field(
                description="Only runs with this status, e.g. failure; every run when empty"
            ),
        ] = None,
        pipeline: Annotated[
            str | None,
            Field(description="One pipeline from pipelines_list; every one when empty"),
        ] = None,
        limit: Annotated[
            int, Field(ge=1, le=100, description="How many, newest first")
        ] = 20,
    ) -> schemas.CiPipelines:
        """The app's runs read live from its CI, newest first: pipeline (`job`), number, status, branch, commit and who started it, with `errors` for a pipeline the CI could not read. Pass a run's number and `job` to pipelines_get or pipelines_logs."""
        project, app = app_in_project(remote, id)

        return remote.ci_pipelines(
            project.id, app.id, pipeline or None, status or None, limit, org_of(project)
        )

    @tool(
        mcp,
        operation("pipelines", "link"),
        aliases=("get_app_ci",),
        annotations=READ_ONLY,
    )
    def get_app_ci(
        id: AppId,
        sync: Annotated[
            bool,
            Field(description="true asks the CI for new runs first (needs app.sync)"),
        ] = False,
    ) -> schemas.CiRuns:
        """The app's CI: `link` says which runner it reads (jenkins with ci_host_id and job, github_actions or gitlab_ci from the code host, none) and `runs` the latest runs imported from it; `error` is what the CI answered when a sync failed."""
        project, app = app_in_project(remote, id)
        organization = org_of(project)

        if sync:
            return remote.sync_app_ci(project.id, app.id, organization)

        return remote.app_ci(project.id, app.id, organization)

    @tool(
        mcp,
        operation("pipelines", "checks"),
        aliases=("get_ci_checks",),
        annotations=READ_ONLY,
    )
    def pipelines_checks(
        id: AppId,
        ref: Annotated[
            str | None,
            Field(
                description="A branch, a commit sha or a pull request number; the app's default branch when empty"
            ),
        ] = None,
    ) -> schemas.CiChecks:
        """The checks of a branch, commit or pull request read live from the app's CI (GitHub Actions and the other checks of the commit): name, status, `elapsed_ms` for a check still queued or running, and the `run` and `job` to pass to pipelines_logs (`job` is the node) when one failed; `problems` names each check that is queued, running or failed, with how long it has waited when the CI gave a start time."""
        project, app = app_in_project(remote, id)

        return remote.ci_checks(project.id, app.id, ref, org_of(project))

    @tool(
        mcp,
        operation("pipelines", "logs"),
        aliases=("get_ci_run_log",),
        annotations=READ_ONLY,
    )
    def pipelines_logs(
        id: AppId,
        number: Annotated[
            int | None,
            Field(
                description="The run's number from pipelines_runs; null reads the latest failed run"
            ),
        ] = None,
        job: Annotated[
            str,
            Field(
                description="The job the run belongs to; empty is the app's linked job, or the failed run's own job when number is null"
            ),
        ] = "",
        start: Annotated[
            int,
            Field(
                ge=0,
                description="Offset to read from; resume at the answer's next_start",
            ),
        ] = 0,
        node: Annotated[
            str | None,
            Field(description="One stage or step of the run, from its stages"),
        ] = None,
        tail: Annotated[
            bool,
            Field(
                description="Read the end of the log instead of a window from `start`: what a finished run ended with"
            ),
        ] = False,
        limit: Annotated[
            int | None,
            Field(
                ge=1,
                le=256 * 1024,
                description="At most this many bytes per answer; 64 KiB when null",
            ),
        ] = None,
    ) -> schemas.CiLogChunk:
        """A CI run's log, read live from the app's CI with the credentials the platform holds: the Jenkins console, a GitHub Actions or GitLab CI job. Without `number` it is the latest failed run's. Capped per answer, console annotations stripped; `tail` reads the end; `more` says the log goes on from `next_start`; secrets are redacted."""
        return run_log(remote, id, number, job, start, node, tail, limit)

    @tool(
        mcp,
        operation("pipelines", "get"),
        aliases=("get_ci_run",),
        annotations=READ_ONLY,
    )
    def pipelines_get(
        id: AppId,
        number: Annotated[
            int | None,
            Field(
                description="The run's number from pipelines_runs; null reads the latest run"
            ),
        ] = None,
        job: Annotated[
            str,
            Field(
                description="The job the run belongs to; empty is the app's linked job, or the latest run's own job when number is null"
            ),
        ] = "",
    ) -> schemas.CiRunDetail:
        """One CI run read live from the app's CI with the credentials the platform holds: status, stages, masked parameters, causes, changes, pending inputs and `waiting`, why a queued run has not started."""
        return pipeline_run(remote, id, number, job)

    @tool(
        mcp,
        operation("pipelines", "queue"),
        aliases=("get_ci_queue",),
        annotations=READ_ONLY,
    )
    def pipelines_queue(id: AppId) -> schemas.CiHostActivity:
        """The queue and executors of the CI server the app is linked to, read live with the credentials the platform holds; a job of an app outside your reach stays anonymous. An app on the code host's own CI has none."""
        return pipeline_queue(remote, id)

    @tool(
        mcp,
        operation("pipelines", "prompt"),
        aliases=("ci_fix_prompt", "pipelines_fix"),
        annotations=READ_ONLY,
    )
    def ci_fix_prompt(
        id: AppId,
        number: Annotated[
            int | None,
            Field(
                description="The failed run's number from pipelines_runs; null is the latest failed run"
            ),
        ] = None,
        job: Annotated[
            str,
            Field(
                description="The job the run belongs to; empty is the app's linked job, or the failed run's own job when number is null"
            ),
        ] = "",
    ) -> str:
        """The Markdown brief that makes any coding agent fix one failed CI run: runner, job, run number and link, ref and commit, the failed stages and tests, the tail of its log (secrets masked), how to reproduce it from the commands the log and the CI configuration name, and how to ship the fix through the platform's git-flow. Same data as the run's page in Pipelines; paste it into any agent terminal or follow it yourself."""
        return failed_run(remote, id, number, job)

    @tool(mcp, annotations=REACHES_OUT)
    def set_app_ci(
        id: AppId,
        job: Annotated[
            str,
            Field(
                description="The job's path on the CI server: folder/name, or folder/name/branch for a multibranch job"
            ),
        ] = "",
        ci_host: Annotated[
            str | None,
            Field(
                description="CI server id from list_ci_hosts; null reads the code host's own CI (GitHub Actions, GitLab CI)"
            ),
        ] = None,
    ) -> schemas.CiLink:
        """Point the app at the pipeline that already builds it, so pipelines_link and pipelines_run read and start it (needs app.release)."""
        project, app = app_in_project(remote, id)

        return remote.link_app_ci(project.id, app.id, ci_host, job, org_of(project))

    @tool(mcp, operation("pipelines", "run"), annotations=REACHES_OUT)
    def pipelines_run(
        id: AppId,
        ref: Annotated[str, Field(min_length=1, description="Branch or tag to build")],
    ) -> schemas.CiStarted:
        """Start the app's linked pipeline on a branch or tag (needs app.flow; app.release when the job deploys or the ref is not a work branch or an open pull request's head). Whatever the pipeline does — tests, a deploy — runs; ask first. Follow it with get_app_ci(sync=true)."""
        project, app = app_in_project(remote, id)

        return remote.run_ci(project.id, app.id, ref, org_of(project))

    @tool(mcp, operation("pipelines", "cancel"), annotations=DESTRUCTIVE)
    def pipelines_cancel(
        id: AppId,
        number: RunNumber,
        job: RunJob = "",
    ) -> schemas.CiRunAction:
        """Ask the app's CI to stop a run (needs app.flow). The CI server is resolved from the app; one that cannot stop runs refuses with the reason. The run ends when the CI has stopped it: read it with pipelines_get."""
        project, app = app_in_project(remote, id)

        return remote.cancel_ci_run(project.id, app.id, number, job, org_of(project))

    @tool(mcp, operation("pipelines", "retry"), annotations=REACHES_OUT)
    def pipelines_retry(
        id: AppId,
        number: RunNumber,
        job: RunJob = "",
    ) -> schemas.CiRunAction:
        """Run a CI run again (needs app.flow; app.release when the job deploys or the run was not on a work branch or an open pull request's head). Whatever the pipeline does — tests, a deploy — runs again; ask first. The CI server is resolved from the app; one that cannot rerun refuses with the reason. Read it with pipelines_get."""
        project, app = app_in_project(remote, id)

        return remote.retry_ci_run(project.id, app.id, number, job, org_of(project))

    @tool(mcp, annotations=READ_ONLY)
    def list_ci_hosts(organization: OrgId = None) -> list[schemas.CiHostRow]:
        """CI servers connected to the organization (never their tokens)."""
        return remote.ci_hosts(organization)

    @tool(mcp, annotations=REACHES_OUT)
    def add_ci_host(
        base_url: Annotated[
            str, Field(description="The server's URL: https://ci.example.com")
        ],
        token_env: Annotated[
            str,
            Field(
                description="Name of the environment variable, where this MCP server runs, that holds the API token; never the token itself"
            ),
        ],
        username: Annotated[
            str, Field(description="The account the token belongs to")
        ] = "",
        name: Annotated[str, Field(description="A label; default Jenkins")] = "",
        kind: Annotated[
            Literal["jenkins"], Field(description="CI server kind, such as jenkins")
        ] = "jenkins",
        organization: OrgId = None,
    ) -> schemas.CiHostRow:
        """Connect a CI server to the organization (needs org.manage and an admin-scoped token). The token is read from `token_env` on this machine and sealed on the platform; ask the user to export it rather than typing it into the chat. test_ci_host checks it afterwards."""
        return remote.add_ci_host(
            kind, base_url, token_from(token_env), username, name, organization
        )

    @tool(mcp, annotations=READ_ONLY)
    def test_ci_host(id: CiHostId, organization: OrgId = None) -> schemas.CiHostTest:
        """Reach a connected CI server with its stored token: ok, or the error it answered."""
        return remote.test_ci_host(id, organization)

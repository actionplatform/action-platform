"""Fix with AI: start the organization's AI agent on an app's vulnerabilities or a failed CI run, and read how a run stands."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, ProjectId, org_of, project_of
from action_platform.remote.client import Remote

KINDS = {"security": "security_fix_ai", "ci": "ci_fix_ai"}


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("pull_requests", "fix"),
        aliases=("fix_with_ai",),
        annotations=REACHES_OUT,
    )
    def fix_with_ai(
        project: ProjectId,
        app: Annotated[
            str, Field(description="app id (from apps_list) or name in the project")
        ],
        kind: Annotated[
            Literal["security", "ci"],
            Field(
                description="security: the vulnerabilities the dependency bump of security_open cannot fix; ci: one failed CI run"
            ),
        ],
        run: Annotated[
            int | None,
            Field(description="the failed run's number, for kind=ci"),
        ] = None,
        job: Annotated[
            str,
            Field(
                description="the CI job of the run, for kind=ci (empty: the app's CI job)"
            ),
        ] = "",
        pull_request: Annotated[
            int | None,
            Field(
                description="kind=security, CI mode: the number of an open fix pull request of the app (security_open's, or a dependency bot's) to commit on instead of opening a new one"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.AiFixQueued:
        (
            """Start Fix with AI for one app (needs app.flow, AI enabled with a key under Settings › AI; tokens count against the organization's monthly AI limit). The organization's mode decides how it runs. CI mode (the default): the model reads and writes the app's files through the code host and nothing runs on the platform; the platform opens an issue, commits on bugfix/<issue>-<slug> through the host's API after its git-flow audit, and opens a draft pull request labelled ai-fix; the app's CI tests it: green marks it ready for review, red starts another attempt on the same branch (3 attempts in all, then failed with the draft kept), no check reported in time leaves it unverified (draft, said untested), and an app with no CI is unverified at once. With `pull_request` (kind=security, CI mode) the run works on the branch of that open fix pull request of the app: it commits there after the same git-flow checks, opens no issue, branch or pull request, and its CI decides as above (red retries on that branch); it is refused when the pull request is not an open fix pull request of the app, is closed or merged, comes from a fork, or sits on a host CI mode does not support. A security fix that needs a lockfile regenerated (a transitive dependency) is refused in CI mode without `pull_request`: use security_open, or pass the app's open fix pull request, which already holds the lockfile change. Sandbox mode (only while a worker's sandbox is ready, else refused with the reason): the model runs the app's own install, build, test and lint commands and its relock in a sandbox, and the platform opens the pull request only when the app's tests pass. It never merges or deploys. A second start of the same target answers the run that has not ended. Answers `job_id`, `mode` and `status`; follow the run with pull_requests_status (the job ends while CI runs), and job_logs for the agent's log."""
            ""
        )
        row = project_of(remote, project, organization)
        target = next(
            (a.id for a in row.apps if app in (a.id, a.registry_id, a.name)), None
        )

        if target is None:
            raise ActionPlatformError(
                f"no app {app!r} in project {row.slug}: apps_list shows them"
            )

        if pull_request is not None and kind != "security":
            raise ActionPlatformError("pull_request applies to kind=security")

        if kind == "ci" and run is None:
            raise ActionPlatformError(
                "kind=ci names the failed run: pipelines_checks or the app's pipelines list it"
            )

        return remote.fix_with_ai(
            row.id, target, KINDS[kind], run, job, pull_request, org_of(row)
        )

    @tool(
        mcp,
        operation("pull_requests", "status"),
        aliases=("ai_fix_run",),
        annotations=READ_ONLY,
    )
    def ai_fix_run(
        project: ProjectId,
        app: Annotated[
            str, Field(description="app id (from apps_list) or name in the project")
        ],
        job_id: Annotated[
            str, Field(description="the run's job_id, as pull_requests_fix answered it")
        ],
        organization: OrgId = None,
    ) -> schemas.AiFixRun:
        """How a Fix with AI run stands: `mode` (ci or sandbox) and `status` — queued, running (the agent works, or an attempt in CI mode), waiting_ci (the draft pull request is open and the app's CI runs; nothing holds a worker), ready (CI green, marked ready for review), unverified (no CI reported: a draft said untested), pr_opened (sandbox mode), no_pr, failed or cancelled — with `reason`, `attempt` of `max_attempts`, the `issue` and `pull_request`, `head_sha` and `events`, the steps the run went through."""
        row = project_of(remote, project, organization)
        target = next(
            (a.id for a in row.apps if app in (a.id, a.registry_id, a.name)), None
        )

        if target is None:
            raise ActionPlatformError(
                f"no app {app!r} in project {row.slug}: apps_list shows them"
            )

        return remote.ai_fix_run(row.id, target, job_id, org_of(row))

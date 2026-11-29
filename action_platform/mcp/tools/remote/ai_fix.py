"""Fix with AI: start the organization's AI agent on an app's vulnerabilities or a failed CI run."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, tool
from action_platform.mcp.tools.remote.common import OrgId, ProjectId, org_of, project_of
from action_platform.remote.client import Remote

KINDS = {"security": "security_fix_ai", "ci": "ci_fix_ai"}


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=REACHES_OUT)
    def fix_with_ai(
        project: ProjectId,
        app: Annotated[
            str, Field(description="app id (from list_apps) or name in the project")
        ],
        kind: Annotated[
            Literal["security", "ci"],
            Field(
                description="security: the vulnerabilities the dependency bump of open_security_fix_pr cannot fix; ci: one failed CI run"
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
        organization: OrgId = None,
    ) -> schemas.AiFixQueued:
        """Start Fix with AI for one app (needs app.flow and AI enabled for the organization under Settings › AI): the organization's model works from the security brief or the failed run's brief in a sandbox on the platform's worker, editing the app's files and running only its own install, build, test and lint commands and its package manager's relock. The platform then runs the app's tests itself and only when they pass commits on a bugfix/<date>-ai-… branch through its git-flow checks and opens the pull request; it never merges or deploys. Answers `job_id`: follow it with job_status and job_logs; the result says pr_opened with the pull request, or no_pr, failed or cancelled with the reason. Refused with the reason while no worker's sandbox is ready (Settings › AI shows it). Tokens count against the organization's monthly AI limit."""
        row = project_of(remote, project, organization)
        target = next(
            (a.id for a in row.apps if app in (a.id, a.registry_id, a.name)), None
        )

        if target is None:
            raise ActionPlatformError(
                f"no app {app!r} in project {row.slug}: list_apps shows them"
            )

        if kind == "ci" and run is None:
            raise ActionPlatformError(
                "kind=ci names the failed run: get_ci_checks or the app's pipelines list it"
            )

        return remote.fix_with_ai(row.id, target, KINDS[kind], run, job, org_of(row))

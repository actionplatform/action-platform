"""Known vulnerabilities in the dependencies of a project's apps, and scanning them now."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, ProjectId, org_of, project_of
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def project_security(
        project: ProjectId,
        filter: Annotated[
            Literal["all", "prod", "fixable"],
            Field(
                description="all, prod (running in a production scope) or fixable (a fixed version exists)"
            ),
        ] = "all",
        page: Annotated[int, Field(ge=1)] = 1,
        per_page: Annotated[int, Field(ge=1, le=100)] = 25,
        organization: OrgId = None,
    ) -> schemas.ProjectSecurity:
        """Known vulnerabilities (OSV.dev) in the dependencies of every app of the project, on the default branch and in what each scope runs: counts by severity, how many run in production and have a fix, the median days to fix; one row per vulnerability with the affected package versions, the apps and where each runs, the dependency path, the fixed version and an open Dependabot pull request when there is one. Ordered by what to fix first: in production, then fix available, then severity, then age. `scanned_at` null means never scanned: call scan_project_security."""
        row = project_of(remote, project, organization)

        return remote.project_security(row.id, filter, page, per_page, org_of(row))

    @tool(mcp, annotations=REACHES_OUT)
    def scan_project_security(
        project: ProjectId, organization: OrgId = None
    ) -> schemas.SecurityScanQueued:
        """Queue a vulnerability scan of every app of the project now (needs app.sync): the lockfiles are read from the code host's API, no clone. Answers the job ids; follow them with job_status, then read project_security."""
        row = project_of(remote, project, organization)

        return remote.scan_project_security(row.id, org_of(row))

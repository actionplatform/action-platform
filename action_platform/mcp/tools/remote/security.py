"""Known vulnerabilities in the dependencies of a project's apps, scanning them now, the fix brief and the platform's fix pull request."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, ProjectId, org_of, project_of
from action_platform.mcp.tools.remote.pending import followed, outcome
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("security", "list"),
        aliases=("project_security",),
        annotations=READ_ONLY,
    )
    def project_security(
        project: ProjectId,
        filter: Annotated[
            Literal["all", "prod", "fixable", "fixed"],
            Field(
                description="all, prod (running in a production scope), fixable (a fixed version exists) or fixed (the history: fixed in every scope in the last 90 days)"
            ),
        ] = "all",
        page: Annotated[
            Annotated[int, Field(ge=1)],
            Field(description="Page of the vulnerabilities table"),
        ] = 1,
        per_page: Annotated[
            Annotated[int, Field(ge=1, le=100)],
            Field(description="Rows per page, up to 100"),
        ] = 25,
        organization: OrgId = None,
    ) -> schemas.ProjectSecurity:
        """Known vulnerabilities (OSV.dev) in the dependencies of every app of the project, on the default branch and in what each scope runs: counts by severity, how many run in production and have a fix, the median days to fix; one row per vulnerability with the affected package versions, the apps and where each runs, the dependency path, the fixed version, an open fix pull request when there is one, and its status per app: open (the default branch is vulnerable), fix_merged (release it), released (the newest release has the fix; deploy it to `deploy_to`). A vulnerability leaves the list only when every scope that ran a vulnerable version runs a fixed release; filter=fixed lists those. Ordered by what to fix first: in production, then fix available, then severity, then age. `scanned_at` null means never scanned: call security_scan."""
        row = project_of(remote, project, organization)

        return remote.project_security(row.id, filter, page, per_page, org_of(row))

    @tool(
        mcp,
        operation("security", "scan"),
        aliases=("scan_project_security",),
        annotations=REACHES_OUT,
    )
    def scan_project_security(
        project: ProjectId, organization: OrgId = None
    ) -> schemas.ProjectSecurity | schemas.Pending:
        """Scan every app of the project for vulnerabilities now (needs app.sync): the lockfiles are read from the code host's API, no clone. It waits for the scan and answers the project's vulnerabilities, as security_list does; one still running after 15 minutes answers its `status`, and security_list shows the result once it ends."""
        row = project_of(remote, project, organization)
        queued = remote.scan_project_security(row.id, org_of(row))
        done = followed(remote, queued.jobs, "security_list shows the result")

        if isinstance(done, schemas.Pending):
            return done

        return remote.project_security(row.id, "all", 1, 25, org_of(row))

    @tool(
        mcp,
        operation("security", "prompt"),
        aliases=("security_fix_prompt", "security_fix"),
        annotations=READ_ONLY,
    )
    def security_fix_prompt(
        project: ProjectId,
        filter: Annotated[
            Literal["all", "prod", "fixable"],
            Field(
                description="all, prod (running in a production scope) or fixable (a fixed version exists)"
            ),
        ] = "all",
        vuln: Annotated[
            str | None,
            Field(description="one vulnerability id or alias, e.g. CVE-2026-31201"),
        ] = None,
        app: Annotated[
            str | None, Field(description="limit the brief to one app id")
        ] = None,
        organization: OrgId = None,
    ) -> str:
        """The Markdown brief that makes any coding agent fix the project's vulnerabilities: scope and counts, context, per-app repository and base branch, each vulnerability in fix-first order with fixed version and dependency path, how to fix per ecosystem, the platform's git-flow rules and how to verify. Accepted risks are listed apart as do-not-change. Same data as the Security tab; paste it into any agent terminal or follow it yourself."""
        row = project_of(remote, project, organization)

        return remote.security_fix_prompt(row.id, filter, vuln, app, org_of(row))

    @tool(
        mcp,
        operation("security", "open"),
        aliases=("open_security_fix_pr",),
        annotations=REACHES_OUT,
    )
    def open_security_fix_pr(
        project: ProjectId,
        app: Annotated[
            str, Field(description="app id (from apps_list) or name in the project")
        ],
        organization: OrgId = None,
    ) -> schemas.SecurityFixQueued | dict[str, Any] | schemas.Pending:
        """Have the platform open the fix pull (merge) request for one app on its code host, any host the platform supports, no Dependabot: the vulnerable dependencies of its default branch bumped to their fixed versions, lockfiles regenerated by their package manager, on a bugfix/<date>-security-<slug> branch from the integration branch (needs app.flow). An open fix pull request of the app is answered as it is (`pull_request`); otherwise it waits for the run and answers what it did — the pull request it opened and what was left unfixed; one still running after 15 minutes answers its `status`, and the code host shows the pull request once it opens."""
        row = project_of(remote, project, organization)
        target = next(
            (a.id for a in row.apps if app in (a.id, a.registry_id, a.name)), None
        )

        if target is None:
            raise ActionPlatformError(
                f"no app {app!r} in project {row.slug}: apps_list shows them"
            )

        queued = remote.open_security_fix_pr(row.id, target, org_of(row))

        if queued.job_id is None:
            return queued

        done = followed(
            remote,
            [queued.job_id],
            "the code host shows the pull request once it opens",
        )

        if isinstance(done, schemas.Pending):
            return done

        return outcome(done)

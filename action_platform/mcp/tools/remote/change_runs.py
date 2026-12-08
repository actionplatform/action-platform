"""Change runs: an app's pending changes, a deploy overlay's included, reach its repository automatically up to the merge or step by step."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import OrgId, ProjectId, org_of, project_of
from action_platform.remote.client import Remote

AppName = Annotated[
    str, Field(description="app id (from apps_list) or name in the project")
]


def _app(row: Any, app: str) -> str:
    target = next(
        (a.id for a in row.apps if app in (a.id, a.registry_id, a.name)), None
    )

    if target is None:
        raise ActionPlatformError(
            f"no app {app!r} in project {row.slug}: apps_list shows them"
        )

    return target


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("apps", "apply"),
        aliases=("apply_overlay",),
        annotations=REACHES_OUT,
    )
    def apply_overlay(
        project: ProjectId,
        app: AppName,
        overlay: Annotated[
            str | None,
            Field(
                description="the deploy target whose overlay is applied first (its name, as Settings › Deploy lists it); empty commits the app's other pending changes"
            ),
        ] = None,
        mode: Annotated[
            Literal["automatic", "manual"] | None,
            Field(
                description="manual stops once the pull request is open; automatic waits on its CI and merges it. Empty: the organization's default (Settings › Git rules)"
            ),
        ] = None,
        release: Annotated[
            bool,
            Field(
                description="automatic only: cut a patch release from the base once merged"
            ),
        ] = False,
        scope: Annotated[
            str | None,
            Field(
                description="with release: deploy the release to this scope once its readiness passes"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.ChangeRun:
        """Commit an app's pending changes, a deploy target's overlay applied first when `overlay` names one, as a change run on the worker.

        The run opens an issue, commits on chore/<issue>-<slug> from the
        git-flow base through the code host's API (platform.toml included
        when the repository's copy differs), audits git-flow and opens the
        pull request. manual stops there: merge it with pull_requests_merge
        once its plan is ok, then release and deploy. automatic waits on the
        pull request's CI without holding a worker, merges it through the
        same gates as pull_requests_merge (CI green, reviews, not a draft,
        git-flow; an app with no CI merges with no check), and with `release`
        cuts a patch release, then with `scope` deploys it once readiness
        passes. A gate that refuses stops the run at that step with the
        reason and leaves the pull request open. Pending deletions are
        refused: use branches_commit. Needs app.configure and app.flow;
        automatic, release and the overlay of a target serving a scope of
        criticality medium or above need app.release. Show the user what will
        happen and wait for a yes first. While a run of the app has not
        ended, a start answers it. Follow it with apps_change.
        """
        if release and mode == "manual":
            raise ActionPlatformError(
                "a release after the merge is part of the automatic flow"
            )

        if scope and not release:
            raise ActionPlatformError(
                "a deploy ships the release the run cuts: pass release=true too"
            )

        row = project_of(remote, project, organization)

        return remote.start_change_run(
            row.id, _app(row, app), mode, overlay, release, scope, org_of(row)
        )

    @tool(
        mcp, operation("apps", "change"), aliases=("change_run",), annotations=READ_ONLY
    )
    def change_run(
        project: ProjectId,
        app: AppName,
        run_id: Annotated[
            str, Field(description="the run's id, as apps_apply answered it")
        ],
        organization: OrgId = None,
    ) -> schemas.ChangeRun:
        """How a change run stands: `status` — queued, running, waiting_ci (nothing holds a worker), releasing, deploying, open (manual: the pull request awaits its merge), blocked (a gate refused; the pull request stays open), failed or done — with `reason`, the `issue`, `branch`, `pull_request`, `release_tag`, `release_job` and `deploy_job` (follow them with job_status), `mergeable` and `events`, the timeline: issue, branch, commit, pull_request, ci, ci_passed, merged, release, released, deploy, deployed, or the step it stopped at."""
        row = project_of(remote, project, organization)

        return remote.change_run(row.id, _app(row, app), run_id, org_of(row))

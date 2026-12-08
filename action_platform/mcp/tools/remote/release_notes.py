"""AI release notes of an app's release: written by the organization's AI provider, checked against the release, put on the host release only when asked."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, tool
from action_platform.mcp.tools.remote.common import AppId, app_in_project, org_of
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("releases", "notes"), annotations=REACHES_OUT)
    def releases_notes(
        id: AppId,
        tag: Annotated[
            str,
            Field(
                description="The release as releases_list shows it: v1.4.0, api/v2.0.0"
            ),
        ],
        dry_run: Annotated[
            bool,
            Field(
                description="true answers the notes and the release body they give without writing; false writes that body on the code host's release"
            ),
        ] = True,
        job: Annotated[
            str | None,
            Field(
                description="The job_id an earlier releases_notes answer for this tag gave, to write those notes instead of asking the model again"
            ),
        ] = None,
    ) -> schemas.ReleaseNotes:
        """Release notes for the app's users, written by the organization's AI provider from the release's conventional changelog, its commits since the previous tag, the pull requests they name and the issues those close (needs app.release; the organization turns AI on in Settings, AI). Every bullet cites the commits, pull requests or issues it comes from; one that cites none of the release's is dropped and listed in `dropped`, and a breaking change a commit declares (`!` or BREAKING CHANGE) is always there with its migration. Defaults to a dry run: show `body` (the notes above the release's conventional changelog), then call again with dry_run=false (and `job` when the first answer gave one) to write it as the body of the tag's release on the code host; that write is audited. CHANGELOG.md is never changed. A run still going after 5 minutes answers its `job_id` and `status`: call again with `job`."""
        project, app = app_in_project(remote, id)

        return remote.release_notes(
            project.id, app.id, tag, dry_run, job, org_of(project)
        )

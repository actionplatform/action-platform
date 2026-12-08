"""The freeze windows that hold production deploys, organization-wide or for one project."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.tools.remote.common import (
    OrgId,
    app_in_project,
    org_of,
    project_of,
)
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("deployments", "freezes"),
        aliases=("list_freezes",),
        annotations=READ_ONLY,
    )
    def list_freezes(
        project: Annotated[
            str | None,
            Field(
                description="project id or slug from projects_list; only the freezes that reach it (organization-wide ones included)"
            ),
        ] = None,
        app: Annotated[
            str | None,
            Field(
                description="app id from apps_list; only the freezes that reach it (organization-wide and its project's, holding every app or this one)"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Freezes:
        """The freeze windows the caller sees: organization-wide ones and those of the projects they reach, with the time zone `starts_at` and `ends_at` are read in. While an enabled freeze is on, a deploy to a scope of a criticality it holds answers 409 (code `frozen`), forced or not; a hotfix release passes and waits for an approval. `can_edit`, `can_create_organization` and `manageable_projects` say what the caller may change."""
        project_id = None
        app_id = None

        if app is not None:
            row, ref = app_in_project(remote, app)
            project_id, app_id, organization = row.id, ref.id, org_of(row)
        elif project is not None:
            row = project_of(remote, project, organization)
            project_id, organization = row.id, org_of(row)

        found = remote.freezes(organization)

        if project_id is None:
            return found

        return found.model_copy(
            update={
                "items": [
                    f
                    for f in found.items
                    if f.project_id in (None, project_id)
                    and (app_id is None or not f.app_ids or app_id in f.app_ids)
                ]
            }
        )

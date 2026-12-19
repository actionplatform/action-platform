"""What the remote tools share: the argument types and how a project or an app is found from what an agent passes."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import schemas
from action_platform.remote.catalog import archived_query, find_app
from action_platform.remote.client import Remote

AppId = Annotated[str, Field(description="App id from apps_list")]
ProjectId = Annotated[
    str,
    Field(description="Project id or slug from projects_list; apps live in projects"),
]
SessionId = Annotated[
    str | None,
    Field(
        description="The agent session this action belongs to, from agent_sessions_create: the platform adds it to the session's timeline. Leave it out when a hook records the session: the platform uses your newest open session on the app"
    ),
]
OrgId = Annotated[
    str | None,
    Field(
        description="Organization id or slug; needed only when the token spans every organization (see organizations_whoami)"
    ),
]


def in_session(session_id: str | None) -> dict[str, str]:
    """The keyword a client call takes for the agent session, only when there is one."""
    return {"session_id": session_id} if session_id else {}


def org_of(row: schemas.ProjectRow) -> str | None:
    """The organization a project row names when the token spans every organization; None when it does not need saying."""
    return row.organization.id if row.organization else None


def organization_for(remote: Remote, organization: str | None = None) -> str | None:
    """`organization` as given; else the only organization the caller's projects belong to, when the token spans every one; else None."""
    if organization:
        return organization

    found = {org_of(row) for row in remote.projects()} - {None}

    return found.pop() if len(found) == 1 else None


def project_of(
    remote: Remote,
    project: str,
    organization: str | None = None,
    archived: schemas.ArchivedFilter = "exclude",
) -> schemas.ProjectRow:
    """The project row for an id or slug; a name the platform does not know is an error the agent can read."""
    for row in remote.projects(organization=organization, **archived_query(archived)):
        if project in (row.id, row.slug):
            return row

    raise ActionPlatformError(f"no project {project!r}: projects_list shows them")


def app_in_project(
    remote: Remote,
    app_id: str,
    names: bool = False,
    shows: str = "apps_list",
    archived: schemas.ArchivedFilter = "exclude",
) -> tuple[schemas.ProjectRow, schemas.AppRef]:
    """(project, app) for an app id from apps_list, which is the registry id the workspace tools use; with `names`, the app's name too."""
    return find_app(remote, app_id, names, shows, archived)

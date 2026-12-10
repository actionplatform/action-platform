"""Context entries: the Markdown notes people keep on an app or a project, read to answer questions about it."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import (
    OrgId,
    app_in_project,
    org_of,
    project_of,
)
from action_platform.remote.client import Remote

App = Annotated[
    str | None,
    Field(description="App id from apps_list: the app's entries; give app or project"),
]
Project = Annotated[
    str | None,
    Field(
        description="Project id or slug from projects_list: the project's own entries; give app or project"
    ),
]
EntryId = Annotated[str, Field(description="Entry id from context_list")]
Tag = Annotated[str | None, Field(description="Only the entries with this tag")]
Tags = Annotated[
    list[str] | None,
    Field(
        description="Up to 10 short words (letters, digits, `.`, `_`, `-`), kept in lower case"
    ),
]
Body = Annotated[
    str | None, Field(description="Markdown, at most 8 KB once encoded as UTF-8")
]


def owner_of(
    remote: Remote, app: str | None, project: str | None, organization: str | None
) -> tuple[str, str | None, str | None]:
    """(project id, app id or None, organization) of the entries an agent names."""
    if (app is None) == (project is None):
        raise ActionPlatformError("give app or project, not both and not neither")

    if app is not None:
        row, ref = app_in_project(remote, app)

        return row.id, ref.id, org_of(row)

    row = project_of(remote, project or "", organization)

    return row.id, None, org_of(row)


def register(mcp: Any, remote: Remote) -> None:
    @tool(mcp, operation("context", "list"), annotations=READ_ONLY)
    def context_list(
        app: App = None,
        project: Project = None,
        tag: Tag = None,
        organization: OrgId = None,
    ) -> schemas.ContextEntries:
        """The context entries people wrote about an app or a project (decisions, conventions, gotchas, who to ask), last changed first, with their full Markdown bodies. Read them before answering a question about the app or project. `can_write` and `can_delete` say what the caller may change."""
        project_id, app_id, org = owner_of(remote, app, project, organization)

        return remote.context_entries(project_id, app_id, tag=tag, organization=org)

    @tool(mcp, operation("context", "search"), annotations=READ_ONLY)
    def context_search(
        query: Annotated[
            str,
            Field(description="Text matched case-insensitively in titles and bodies"),
        ],
        app: App = None,
        project: Project = None,
        tag: Tag = None,
        organization: OrgId = None,
    ) -> schemas.ContextEntries:
        """The context entries of an app or a project whose title or body contains `query` (plain text, case-insensitive, no ranking)."""
        project_id, app_id, org = owner_of(remote, app, project, organization)

        return remote.context_entries(
            project_id, app_id, q=query, tag=tag, organization=org
        )

    @tool(mcp, operation("context", "get"), annotations=READ_ONLY)
    def context_get(
        id: EntryId,
        app: App = None,
        project: Project = None,
        organization: OrgId = None,
    ) -> schemas.ContextEntry:
        """One context entry of an app or a project, with its Markdown body."""
        project_id, app_id, org = owner_of(remote, app, project, organization)

        return remote.context_entry(project_id, id, app_id, org)

    @tool(mcp, operation("context", "add"), annotations=REACHES_OUT)
    def context_add(
        title: Annotated[str, Field(description="Up to 200 characters")],
        body: Body = None,
        tags: Tags = None,
        app: App = None,
        project: Project = None,
        organization: OrgId = None,
    ) -> schemas.ContextEntry:
        """Add a context entry to an app or a project; everyone who reads it sees it. Needs app.configure (developer or higher). Show the user the entry before calling."""
        project_id, app_id, org = owner_of(remote, app, project, organization)
        payload = {"title": title, "body": body or "", "tags": tags or []}

        return remote.create_context_entry(project_id, payload, app_id, org)

    @tool(mcp, operation("context", "edit"), annotations=REACHES_OUT)
    def context_edit(
        id: EntryId,
        title: Annotated[str | None, Field(description="New title")] = None,
        body: Body = None,
        tags: Tags = None,
        app: App = None,
        project: Project = None,
        organization: OrgId = None,
    ) -> schemas.ContextEntry:
        """Change the title, the body or the tags of a context entry; what is not given stays. The body is replaced as a whole. Needs app.configure (developer or higher)."""
        payload = {
            k: v
            for k, v in (("title", title), ("body", body), ("tags", tags))
            if v is not None
        }

        if not payload:
            raise ActionPlatformError("give title, body or tags: nothing to change")

        project_id, app_id, org = owner_of(remote, app, project, organization)

        return remote.update_context_entry(project_id, id, payload, app_id, org)

    @tool(mcp, operation("context", "remove"), annotations=DESTRUCTIVE)
    def context_remove(
        id: EntryId,
        app: App = None,
        project: Project = None,
        organization: OrgId = None,
    ) -> schemas.Removed:
        """Delete a context entry; there is no history to bring it back. Needs app.configure and the maintainer role or higher. Ask first."""
        project_id, app_id, org = owner_of(remote, app, project, organization)
        remote.delete_context_entry(project_id, id, app_id, org)

        return schemas.Removed(removed=[id])

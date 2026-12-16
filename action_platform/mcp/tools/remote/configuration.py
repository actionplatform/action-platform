"""platform.toml, deploy overlays and services in an app's clone, and the commit that keeps them."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, SessionId, in_session
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("apps", "manifest"),
        annotations=READ_ONLY,
    )
    def read_manifest(id: AppId) -> schemas.ManifestText:
        """The app's platform.toml as the platform renders it (`content`), the repository's file as it is (`file`), and `omitted`: the tables of the file the rendering leaves out or holds differently, such as [[scopes]], which the platform keeps as its own scopes. Read it before apps_configure replaces it."""
        return remote.manifest(id)

    @tool(
        mcp,
        operation("apps", "configure"),
        annotations=REACHES_OUT,
    )
    def write_manifest(
        id: AppId, content: Annotated[str, Field(description="Full platform.toml")]
    ) -> schemas.ConfigurationChanged:
        """Replace platform.toml: saved on the platform, then written into the clone as a pending change (mirrored=true) for branches_commit to commit. Validated as TOML. Needs app.configure; adding, removing or editing a deploy target that serves a scope of criticality medium or above, or changing [project] runtime while one does, needs app.release."""
        remote.write_manifest(id, content)

        return remote.export_manifest(id)

    @tool(
        mcp, operation("apps", "cloud"), aliases=("set_cloud",), annotations=REACHES_OUT
    )
    def set_cloud(
        id: AppId,
        target: Annotated[str, Field(description="aws/lambda, aws/amplify, docker")],
        source: Annotated[
            str | None,
            Field(
                description="Name of a custom template repository from templates_list; default official"
            ),
        ] = None,
    ) -> schemas.ConfigurationChanged:
        """Apply a deploy overlay to the clone and set [deploy] target. Commit afterwards with branches_commit. The target serves every scope, so an app with a scope of criticality medium or above needs app.release."""
        return remote.set_cloud(id, target, source)

    @tool(
        mcp,
        operation("services", "add"),
        aliases=("apps_service", "add_service"),
        annotations=REACHES_OUT,
    )
    def add_service(
        id: AppId,
        name: Annotated[str, Field(description="postgres, ...")],
        provider: Annotated[
            str | None,
            Field(
                description="Where the service runs: docker for local development, aws-rds or aws for AWS"
            ),
        ] = None,
        source: Annotated[
            str | None,
            Field(
                description="Name of a custom template repository from templates_list; default official"
            ),
        ] = None,
    ) -> schemas.ConfigurationChanged:
        """Add services/<name>/ to the clone. Commit afterwards with branches_commit. Needs app.configure; when the clone's [deploy] it saves adds, removes or edits a deploy target serving a scope of criticality medium or above, it needs app.release."""
        return remote.add_service(id, name, provider, source)

    @tool(
        mcp,
        operation("branches", "commit"),
        annotations=REACHES_OUT,
    )
    def commit_changes(
        id: AppId,
        message: Annotated[str, Field(description="Conventional Commit message")],
        branch_kind: Annotated[
            str | None,
            Field(
                description="With branch_code: commit on a new <kind>/<code> branch first"
            ),
        ] = None,
        branch_code: Annotated[
            str | None,
            Field(
                description="Issue or ticket code for the new branch, with branch_kind"
            ),
        ] = None,
        branch_slug: Annotated[
            str | None, Field(description="Optional words for the new branch name")
        ] = None,
        pull_request: Annotated[
            bool, Field(description="Push and open a pull request for the branch")
        ] = False,
        session_id: SessionId = None,
    ) -> schemas.Committed:
        """Commit what apps_configure, apps_cloud or services_add changed in the clone.

        Protected branches (main, master, develop) refuse direct commits —
        pass branch_kind and branch_code to move the changes onto a new
        branch, and pull_request=true to open the PR in the same call.
        Needs app.configure.
        """
        branch = (
            {"kind": branch_kind, "code": branch_code, "slug": branch_slug}
            if branch_kind and branch_code
            else None
        )

        return remote.commit(
            id, message, True, branch, pull_request, **in_session(session_id)
        )

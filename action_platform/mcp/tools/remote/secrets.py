"""An app's secrets, one value per name and scope, kept in the organization's default backend: list, set, retry and delete them, read the access log and the organization's connections. No tool ever returns a value."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, READ_ONLY, tool
from action_platform.mcp.tools.remote.common import AppId, OrgId, app_in_project
from action_platform.remote.client import Remote

SecretId = Annotated[str, Field(description="A secret id from secrets_list")]


def register(mcp: Any, remote: Remote) -> None:
    def placed(app: str) -> tuple[str, str]:
        project, ref = app_in_project(remote, app)

        return project.id, ref.id

    @tool(mcp, operation("secrets", "list"), annotations=READ_ONLY)
    def secrets_list(app: AppId) -> schemas.Secrets:
        """The app's secrets: name, version, who changed it and, per scope, `pending`, `applied` or `failed` with the error. Never a value."""
        return remote.secrets(*placed(app))

    @tool(mcp, operation("secrets", "set"), annotations=DESTRUCTIVE)
    def secrets_set(
        app: AppId,
        name: Annotated[
            str,
            Field(description="Secret name, such as DB_URL: letters, digits, _ . -"),
        ],
        value: Annotated[
            str,
            Field(
                description="The value, written to the backend only: never stored on the platform nor returned"
            ),
        ],
        scopes: Annotated[
            list[str] | None,
            Field(
                description="Scope names (scopes_list): required for a new secret; for an existing one, its new set of scopes, a scope left out losing its value"
            ),
        ] = None,
        id: Annotated[
            str | None,
            Field(
                description="The secret id from secrets_list to overwrite; none registers a new secret"
            ),
        ] = None,
    ) -> schemas.SecretRow:
        """Register a secret on one or several scopes, or overwrite one (`id`) as a new version, through the organization's default connection; each scope ends `applied` or `failed` on its own. Needs secrets.manage and the secrets service on the app (apps_service secrets). Ask the user before writing a value."""
        project_id, app_id = placed(app)

        if id is not None:
            return remote.overwrite_secret(project_id, app_id, id, value, scopes)

        if not scopes:
            raise ActionPlatformError(
                "a new secret needs scopes: pass one or several scope names"
            )

        return remote.create_secret(project_id, app_id, name, value, scopes)

    @tool(mcp, operation("secrets", "retry"), annotations=DESTRUCTIVE)
    def secrets_retry(
        app: AppId,
        id: SecretId,
        scope: Annotated[str, Field(description="The `pending` or `failed` scope")],
        value: Annotated[
            str | None,
            Field(
                description="The value to write; none copies the current version from a scope where it was applied"
            ),
        ] = None,
    ) -> schemas.SecretRow:
        """Write a scope of a secret again after it failed. Needs secrets.manage."""
        return remote.retry_secret(*placed(app), id, scope, value)

    @tool(mcp, operation("secrets", "delete"), annotations=DESTRUCTIVE)
    def secrets_delete(app: AppId, id: SecretId) -> schemas.SecretDeleted:
        """Remove a secret's value from every scope, then the secret; a scope the backend refuses stays `failed` with the secret and the call answers 409, deleting again retries it. Needs secrets.manage. Ask the user first."""
        remote.delete_secret(*placed(app), id)

        return schemas.SecretDeleted(deleted=id)

    @tool(mcp, operation("secrets", "log"), annotations=READ_ONLY)
    def secrets_log(
        app: AppId,
        limit: Annotated[
            int, Field(ge=1, le=500, description="Newest lines to read")
        ] = 100,
    ) -> schemas.SecretAccessLog:
        """Every write to the app's secrets, newest first: who, which secret and scope, what (`created`, `updated`, `retried`, `deleted`) and how it ended. Needs secrets.manage."""
        return remote.secrets_access_log(*placed(app), limit)

    @tool(mcp, operation("secrets", "connections"), annotations=READ_ONLY)
    def secrets_connections(organization: OrgId = None) -> schemas.SecretConnections:
        """The organization's secret connections (the default first, with the state of its last test) and the secret backends the installed plugins provide. Needs org.manage."""
        return remote.secret_connections(organization)

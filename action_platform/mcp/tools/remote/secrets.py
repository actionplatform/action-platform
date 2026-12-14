"""An app's secrets, one value per name and scope, kept in the organization's default backend: list, get, create, update, retry and delete them (`services_secrets_*`), read the access log and the organization's connections, and handle the runtime tokens an application reads them with. No tool ever returns a value."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from action_platform.core.exception import ActionPlatformError
from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, READ_ONLY, legacy_tool, tool
from action_platform.mcp.tools.remote.common import AppId, OrgId, app_in_project
from action_platform.remote.client import Remote

SERVICES = "services"

SecretId = Annotated[str, Field(description="A secret id from services_secrets_list")]
SecretRef = Annotated[
    str, Field(description="A secret name, or its id from services_secrets_list")
]
SecretName = Annotated[
    str, Field(description="Secret name, such as DB_URL: letters, digits, _ . -")
]
Value = Annotated[
    str,
    Field(
        description="The value, asked of the user: written to the backend only, never stored on the platform nor returned"
    ),
]
Scopes = Annotated[
    list[str], Field(min_length=1, description="Scope names (scopes_list)")
]
RetryScope = Annotated[str, Field(description="The `pending` or `failed` scope")]
RetryValue = Annotated[
    str | None,
    Field(
        description="The value to write; none copies the current version from a scope where it was applied"
    ),
]
TokenId = Annotated[str, Field(description="A runtime token id from secrets_tokens")]


def register(mcp: Any, remote: Remote) -> None:
    def placed(app: str) -> tuple[str, str]:
        project, ref = app_in_project(remote, app)

        return project.id, ref.id

    def found(project_id: str, app_id: str, secret: str) -> str:
        return remote.find_secret(project_id, app_id, secret).id

    @tool(mcp, operation("secrets", "list", SERVICES), annotations=READ_ONLY)
    def services_secrets_list(app: AppId) -> schemas.Secrets:
        """The app's secrets: name, version, who changed it and, per scope, `pending`, `applied` or `failed` with the error. Never a value. Needs secrets.view."""
        return remote.secrets(*placed(app))

    @tool(mcp, operation("secrets", "get", SERVICES), annotations=READ_ONLY)
    def services_secrets_get(app: AppId, secret: SecretRef) -> schemas.SecretRow:
        """One secret of the app: name, version, who changed it and when, and per scope `pending`, `applied` or `failed` with the error. Never a value. Needs secrets.view."""
        project_id, app_id = placed(app)

        return remote.get_secret(project_id, app_id, found(project_id, app_id, secret))

    @tool(
        mcp,
        operation("secrets", "create", SERVICES),
        aliases=(),
        annotations=DESTRUCTIVE,
    )
    def services_secrets_create(
        app: AppId, name: SecretName, value: Value, scopes: Scopes
    ) -> schemas.SecretRow:
        """Register a new secret on one or several scopes through the organization's default connection; each scope ends `applied` or `failed` on its own. A name the app already has is refused: use services_secrets_update. Needs secrets.write, and app.release for a scope of criticality medium or above and the secrets service on the app (apps_service secrets). Ask the user for the value first."""
        project_id, app_id = placed(app)

        if any(row.name == name for row in remote.secrets(project_id, app_id).items):
            raise ActionPlatformError(
                f"secret {name} already exists in this app: use services_secrets_update"
            )

        return remote.create_secret(project_id, app_id, name, value, scopes)

    @tool(mcp, operation("secrets", "update", SERVICES), annotations=DESTRUCTIVE)
    def services_secrets_update(
        app: AppId,
        secret: SecretRef,
        value: Value,
        scopes: Annotated[
            list[str] | None,
            Field(
                description="The secret's new set of scopes (scopes_list); a scope left out loses its value. None keeps the current scopes"
            ),
        ] = None,
    ) -> schemas.SecretRow:
        """Write a new value to a secret as a new version, everywhere it is applied or on the `scopes` given. Needs secrets.write, and app.release for a scope of criticality medium or above. Ask the user for the value first, and confirm before passing scopes that drop one."""
        project_id, app_id = placed(app)
        row = remote.find_secret(project_id, app_id, secret)
        kept = scopes or [s.scope for s in row.scopes]

        return remote.overwrite_secret(project_id, app_id, row.id, value, kept)

    @tool(
        mcp,
        operation("secrets", "retry", SERVICES),
        aliases=(),
        annotations=DESTRUCTIVE,
    )
    def services_secrets_retry(
        app: AppId, secret: SecretRef, scope: RetryScope, value: RetryValue = None
    ) -> schemas.SecretRow:
        """Write a scope of a secret again after it failed. Needs secrets.write."""
        project_id, app_id = placed(app)

        return remote.retry_secret(
            project_id, app_id, found(project_id, app_id, secret), scope, value
        )

    @tool(
        mcp,
        operation("secrets", "delete", SERVICES),
        aliases=(),
        annotations=DESTRUCTIVE,
    )
    def services_secrets_delete(app: AppId, secret: SecretRef) -> schemas.SecretDeleted:
        """Remove a secret's value from every scope, then the secret; a scope the backend refuses stays `failed` with the secret and the call answers 409, deleting again retries it. Needs secrets.delete. Ask the user first."""
        project_id, app_id = placed(app)
        id = found(project_id, app_id, secret)
        remote.delete_secret(project_id, app_id, id)

        return schemas.SecretDeleted(deleted=id)

    @tool(mcp, operation("secrets", "log", SERVICES), annotations=READ_ONLY)
    def services_secrets_log(
        app: AppId,
        limit: Annotated[
            int, Field(ge=1, le=500, description="Newest lines to read")
        ] = 100,
    ) -> schemas.SecretAccessLog:
        """Every write to the app's secrets, newest first: who, which secret and scope, what (`created`, `updated`, `retried`, `deleted`) and how it ended. Needs secrets.audit."""
        return remote.secrets_access_log(*placed(app), limit)

    @legacy_tool(mcp, "secrets_set", "services_secrets_create", annotations=DESTRUCTIVE)
    def secrets_set(
        app: AppId,
        name: SecretName,
        value: Value,
        scopes: Annotated[
            list[str] | None,
            Field(
                description="Scope names (scopes_list): required for a new secret; for an existing one, its new set of scopes, a scope left out losing its value"
            ),
        ] = None,
        id: Annotated[
            str | None,
            Field(description="The secret id to overwrite; none looks the name up"),
        ] = None,
    ) -> schemas.SecretRow:
        """Create the secret when the name is new in the app, else write a new value to it (services_secrets_create and services_secrets_update). Needs secrets.write. Ask the user before writing a value."""
        project_id, app_id = placed(app)
        ref = id or name
        rows = remote.secrets(project_id, app_id).items

        if not any(row.id == ref or row.name == ref for row in rows):
            if not scopes:
                raise ActionPlatformError(
                    "a new secret needs scopes: pass one or several scope names"
                )

            return remote.create_secret(project_id, app_id, name, value, scopes)

        row = remote.find_secret(project_id, app_id, ref)

        return remote.overwrite_secret(project_id, app_id, row.id, value, scopes)

    @legacy_tool(
        mcp, "secrets_retry", "services_secrets_retry", annotations=DESTRUCTIVE
    )
    def secrets_retry(
        app: AppId, id: SecretId, scope: RetryScope, value: RetryValue = None
    ) -> schemas.SecretRow:
        """Write a scope of a secret again after it failed. Needs secrets.write."""
        return remote.retry_secret(*placed(app), id, scope, value)

    @legacy_tool(
        mcp, "secrets_delete", "services_secrets_delete", annotations=DESTRUCTIVE
    )
    def secrets_delete(app: AppId, id: SecretId) -> schemas.SecretDeleted:
        """Remove a secret's value from every scope, then the secret. Needs secrets.delete. Ask the user first."""
        remote.delete_secret(*placed(app), id)

        return schemas.SecretDeleted(deleted=id)

    @tool(mcp, operation("secrets", "connections"), annotations=READ_ONLY)
    def secrets_connections(organization: OrgId = None) -> schemas.SecretConnections:
        """The organization's secret connections (the default first, with the state of its last test) and the secret backends the installed plugins provide. Needs org.manage."""
        return remote.secret_connections(organization)

    @tool(mcp, operation("secrets", "tokens"), annotations=READ_ONLY)
    def secrets_tokens(app: AppId) -> schemas.RuntimeTokens:
        """The app's runtime tokens, newest first: name, scope, prefix, when and from which address last used (a token read from an unexpected address may have leaked: revoke it), when it expires, the networks it is read from and when revoked. Never the token itself. Needs secrets.view."""
        return remote.runtime_tokens(*placed(app))

    @tool(mcp, operation("secrets", "issue"), annotations=DESTRUCTIVE)
    def secrets_issue(
        app: AppId,
        scope: Annotated[
            str, Field(description="The one scope (scopes_list) the token reads")
        ],
        name: Annotated[
            str, Field(description="A label for the token; the scope when empty")
        ] = "",
        expires_in_days: Annotated[
            int | None,
            Field(
                ge=1,
                le=3650,
                description="Days until the token stops working; null for never, or the organization's maximum (secrets_policy) when it has one",
            ),
        ] = None,
        allowed_cidrs: Annotated[
            list[str] | None,
            Field(
                description="Networks (CIDR or address) the token may be read from; a read from elsewhere answers 403 and is logged. Empty for anywhere",
            ),
        ] = None,
    ) -> schemas.RuntimeTokenIssued:
        """Issue a read-only runtime token for one scope of the app: the application sends it as `Authorization: Bearer` to `GET /api/v1/runtime/secrets` and the platform reads the values for it. `token` is answered once and never again: hand it to the user to store in the application's environment, never write it into a file or a commit. Needs secrets.token and the secrets service on the app. Ask the user first."""
        return remote.issue_runtime_token(
            *placed(app), scope, name, expires_in_days, allowed_cidrs
        )

    @tool(mcp, operation("secrets", "revoke"), annotations=DESTRUCTIVE)
    def secrets_revoke(app: AppId, id: TokenId) -> schemas.RuntimeTokenRevoked:
        """Revoke a runtime token for good: the application using it can no longer read secrets. Needs secrets.token. Ask the user first."""
        remote.revoke_runtime_token(*placed(app), id)

        return schemas.RuntimeTokenRevoked(revoked=id)

    @tool(mcp, operation("secrets", "policy"), annotations=READ_ONLY)
    def secrets_policy(organization: OrgId = None) -> schemas.SecretPolicy:
        """The organization's maximum runtime token lifetime in days; null when tokens live until revoked. Needs org.manage."""
        return remote.secret_policy(organization)

    @tool(mcp, operation("secrets", "cap"), annotations=DESTRUCTIVE)
    def secrets_cap(
        runtime_token_max_days: Annotated[
            int | None,
            Field(
                ge=1,
                le=3650,
                description="The longest a runtime token issued from now on may live, in days; null lifts the cap",
            ),
        ],
        organization: OrgId = None,
    ) -> schemas.SecretPolicy:
        """Cap the lifetime of the organization's runtime tokens: a token asked for longer is refused, one asked without expiry gets the cap. Tokens already issued keep their expiry. Needs org.manage. Ask the user first."""
        return remote.set_secret_policy(runtime_token_max_days, organization)

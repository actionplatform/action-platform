"""An app's secrets — listed, read, registered, overwritten, retried and deleted, values sent and never read back —, its runtime tokens and the organization's secret connections."""

from __future__ import annotations

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.resources.base import Resource, _as, _segment
from action_platform.remote.schemas import (
    RuntimeTokenIssued,
    RuntimeTokens,
    SecretAccessLog,
    SecretConnections,
    SecretPolicy,
    SecretRow,
    Secrets,
)


class SecretsAPI(Resource):
    def secrets(self, project_id: str, app_id: str) -> Secrets:
        return _as(
            Secrets,
            self._call(
                "GET",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets",
            ),
        )

    def get_secret(self, project_id: str, app_id: str, secret_id: str) -> SecretRow:
        return _as(
            SecretRow,
            self._call(
                "GET",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/{_segment(secret_id)}",
            ),
        )

    def find_secret(self, project_id: str, app_id: str, ref: str) -> SecretRow:
        """The app's secret whose id is `ref`, else the one secret named `ref`; a name several secrets hold is refused with their ids."""
        rows = self.secrets(project_id, app_id).items

        for row in rows:
            if row.id == ref:
                return row

        named = [row for row in rows if row.name == ref]

        if not named:
            raise ActionPlatformError(f"no secret {ref} in this app")

        if len(named) > 1:
            ids = ", ".join(row.id for row in named)

            raise ActionPlatformError(
                f"{len(named)} secrets are named {ref} ({ids}): pass the id"
            )

        return named[0]

    def create_secret(
        self, project_id: str, app_id: str, name: str, value: str, scopes: list[str]
    ) -> SecretRow:
        return _as(
            SecretRow,
            self._call(
                "POST",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets",
                {"name": name, "value": value, "scopes": scopes},
            ),
        )

    def overwrite_secret(
        self,
        project_id: str,
        app_id: str,
        secret_id: str,
        value: str,
        scopes: list[str] | None = None,
    ) -> SecretRow:
        return _as(
            SecretRow,
            self._call(
                "PUT",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/{_segment(secret_id)}",
                {"value": value, "scopes": scopes},
            ),
        )

    def retry_secret(
        self,
        project_id: str,
        app_id: str,
        secret_id: str,
        scope: str,
        value: str | None = None,
    ) -> SecretRow:
        return _as(
            SecretRow,
            self._call(
                "POST",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/{_segment(secret_id)}/scopes/{_segment(scope)}/retry",
                {"value": value},
            ),
        )

    def delete_secret(self, project_id: str, app_id: str, secret_id: str) -> None:
        self._call(
            "DELETE",
            f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/{_segment(secret_id)}",
        )

    def secrets_access_log(
        self, project_id: str, app_id: str, limit: int = 100
    ) -> SecretAccessLog:
        return _as(
            SecretAccessLog,
            self._call(
                "GET",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/access-log",
                None,
                limit=limit,
            ),
        )

    def runtime_tokens(self, project_id: str, app_id: str) -> RuntimeTokens:
        return _as(
            RuntimeTokens,
            self._call(
                "GET",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/runtime-tokens",
            ),
        )

    def issue_runtime_token(
        self,
        project_id: str,
        app_id: str,
        scope: str,
        name: str = "",
        expires_in_days: int | None = None,
        allowed_cidrs: list[str] | None = None,
    ) -> RuntimeTokenIssued:
        return _as(
            RuntimeTokenIssued,
            self._call(
                "POST",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/runtime-tokens",
                {
                    "scope": scope,
                    "name": name,
                    "expires_in_days": expires_in_days,
                    "allowed_cidrs": allowed_cidrs or [],
                },
            ),
        )

    def revoke_runtime_token(self, project_id: str, app_id: str, token_id: str) -> None:
        self._call(
            "DELETE",
            f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/services/secrets/runtime-tokens/{_segment(token_id)}",
        )

    def secret_connections(self, organization: str | None = None) -> SecretConnections:
        return _as(
            SecretConnections,
            self._call("GET", "services/secrets/connections", None, organization),
        )

    def secret_policy(self, organization: str | None = None) -> SecretPolicy:
        return _as(
            SecretPolicy,
            self._call("GET", "services/secrets/policy", None, organization),
        )

    def set_secret_policy(
        self, runtime_token_max_days: int | None, organization: str | None = None
    ) -> SecretPolicy:
        return _as(
            SecretPolicy,
            self._call(
                "PUT",
                "services/secrets/policy",
                {"runtime_token_max_days": runtime_token_max_days},
                organization,
            ),
        )

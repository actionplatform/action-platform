"""Branch protection of an app on its code host."""

from __future__ import annotations

from action_platform.remote.resources.base import (
    Resource,
    _as,
    _or_held,
)
from action_platform.remote.schemas import (
    ApprovalHeld,
    Protection,
    ProtectionDefault,
)


class ProtectionAPI(Resource):
    def protection(
        self,
        project: str,
        app: str,
        refresh: bool = False,
        organization: str | None = None,
    ) -> Protection:
        return _as(
            Protection,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/protection",
                None,
                organization,
                refresh="true" if refresh else None,
            ),
        )

    def set_protection(
        self,
        project: str,
        app: str,
        enforce: bool | None,
        organization: str | None = None,
    ) -> Protection | ApprovalHeld:
        return _or_held(
            Protection,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/protection",
                {"enforce": enforce},
                organization,
            ),
        )

    def apply_protection(
        self, project: str, app: str, organization: str | None = None
    ) -> Protection:
        return _as(
            Protection,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/protection/apply",
                None,
                organization,
            ),
        )

    def protection_default(self, organization: str | None = None) -> ProtectionDefault:
        return _as(
            ProtectionDefault,
            self._call("GET", "settings/protection", None, organization),
        )

    def set_protection_default(
        self, enforce: bool, organization: str | None = None
    ) -> ProtectionDefault:
        return _as(
            ProtectionDefault,
            self._call(
                "PUT", "settings/protection", {"enforce": enforce}, organization
            ),
        )

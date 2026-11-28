"""Known vulnerabilities of a project's apps, and a scan of them now."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import (
    AppSecurityList,
    ProjectSecurity,
    SecurityScanQueued,
)


class SecurityAPI(Resource):
    def project_security(
        self,
        project: str,
        filter: str = "all",
        page: int = 1,
        per_page: int = 25,
        organization: str | None = None,
    ) -> ProjectSecurity:
        return _as(
            ProjectSecurity,
            self._call(
                "GET",
                f"projects/{project}/security",
                None,
                organization,
                filter=filter,
                page=str(page),
                per_page=str(per_page),
            ),
        )

    def project_security_apps(
        self, project: str, organization: str | None = None
    ) -> AppSecurityList:
        return _as(
            AppSecurityList,
            self._call("GET", f"projects/{project}/security/apps", None, organization),
        )

    def scan_project_security(
        self, project: str, organization: str | None = None
    ) -> SecurityScanQueued:
        return _as(
            SecurityScanQueued,
            self._call("POST", f"projects/{project}/security/scan", None, organization),
        )

"""Known vulnerabilities of a project's apps, a scan of them now, the fix brief and the platform's fix pull request."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import (
    AppSecurityList,
    ProjectSecurity,
    SecurityFixQueued,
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

    def open_security_fix_pr(
        self, project: str, app: str, organization: str | None = None
    ) -> SecurityFixQueued:
        return _as(
            SecurityFixQueued,
            self._call(
                "POST",
                f"projects/{project}/security/fix-pr",
                {"app_id": app},
                organization,
            ),
        )

    def security_fix_prompt(
        self,
        project: str,
        filter: str = "all",
        vuln: str | None = None,
        app: str | None = None,
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/security/prompt",
            None,
            organization,
            filter=filter,
            vuln=vuln,
            app=app,
        )

        return str((body or {}).get("markdown", ""))

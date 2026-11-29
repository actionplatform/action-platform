"""Code hosts and the organizations brought in from them."""

from __future__ import annotations

from action_platform.remote.resources.base import (
    Resource,
    _as,
)
from action_platform.remote.schemas import (
    AppHost,
    HostRow,
    ImportOrganizations,
    ImportPreview,
    JobQueued,
    ProjectInstallPlan,
)


class AdoptionAPI(Resource):
    def set_app_host(
        self,
        project: str,
        app: str,
        host_id: str | None,
        organization: str | None = None,
    ) -> AppHost:
        return _as(
            AppHost,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/host",
                {"source_host_id": host_id},
                organization,
            ),
        )

    def hosts(self, organization: str | None = None) -> list[HostRow]:
        return _as(list[HostRow], self._call("GET", "hosts", None, organization))

    def import_organizations(
        self, host: str, organization: str | None = None
    ) -> ImportOrganizations:
        return _as(
            ImportOrganizations,
            self._call(
                "GET", "import/github/organizations", None, organization, host=host
            ),
        )

    def import_preview(
        self, host: str, login: str, organization: str | None = None
    ) -> ImportPreview:
        return _as(
            ImportPreview,
            self._call(
                "GET",
                f"import/github/organizations/{login}",
                None,
                organization,
                host=host,
            ),
        )

    def import_organization(
        self, body: dict, organization: str | None = None
    ) -> JobQueued:
        return _as(JobQueued, self._call("POST", "import/github", body, organization))

    def preview_install(
        self, project: str, body: dict, organization: str | None = None
    ) -> JobQueued:
        return _as(
            JobQueued,
            self._call(
                "POST",
                f"projects/{project}/install",
                {**body, "dry_run": True},
                organization,
            ),
        )

    def install_plan(
        self, project: str, job: str | None = None, organization: str | None = None
    ) -> ProjectInstallPlan:
        return _as(
            ProjectInstallPlan,
            self._call(
                "GET", f"projects/{project}/install/plan", None, organization, job=job
            ),
        )

    def adoption_prompt(
        self,
        project: str,
        app: str,
        job: str | None = None,
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/adoption/{app}/prompt",
            None,
            organization,
            job=job,
        )

        return str((body or {}).get("markdown", ""))

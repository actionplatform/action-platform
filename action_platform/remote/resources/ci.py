"""The CI behind an app and the CI servers of an organization."""

from __future__ import annotations

from action_platform.remote.resources.base import (
    Resource,
    _as,
)
from action_platform.remote.schemas import (
    CiChecks,
    CiHostActivity,
    CiHostRow,
    CiHostTest,
    CiLink,
    CiLogChunk,
    CiPipelines,
    CiRunAction,
    CiRunDetail,
    CiRuns,
    CiStarted,
)


class CiAPI(Resource):
    def app_ci(
        self,
        project: str,
        app: str,
        organization: str | None = None,
        source: str | None = None,
    ) -> CiRuns:
        return _as(
            CiRuns,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ci",
                None,
                organization,
                source=source,
            ),
        )

    def sync_app_ci(
        self,
        project: str,
        app: str,
        organization: str | None = None,
        source: str | None = None,
    ) -> CiRuns:
        return _as(
            CiRuns,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ci/sync",
                None,
                organization,
                source=source,
            ),
        )

    def link_app_ci(
        self,
        project: str,
        app: str,
        ci_host_id: str | None,
        job: str,
        organization: str | None = None,
    ) -> CiLink:
        return _as(
            CiLink,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/ci",
                {"ci_host_id": ci_host_id, "job": job},
                organization,
            ),
        )

    def run_ci(
        self, project: str, app: str, ref: str, organization: str | None = None
    ) -> CiStarted:
        return _as(
            CiStarted,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ci/run",
                {"ref": ref},
                organization,
            ),
        )

    def cancel_ci_run(
        self,
        project: str,
        app: str,
        number: int,
        job: str = "",
        organization: str | None = None,
    ) -> CiRunAction:
        return _as(
            CiRunAction,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ci/runs/{number}/cancel",
                None,
                organization,
                job=job,
            ),
        )

    def retry_ci_run(
        self,
        project: str,
        app: str,
        number: int,
        job: str = "",
        organization: str | None = None,
    ) -> CiRunAction:
        return _as(
            CiRunAction,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ci/runs/{number}/retry",
                None,
                organization,
                job=job,
            ),
        )

    def ci_pipelines(
        self,
        project: str,
        app: str,
        job: str | None = None,
        status: str | None = None,
        limit: int = 50,
        organization: str | None = None,
    ) -> CiPipelines:
        return _as(
            CiPipelines,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ci/runs",
                None,
                organization,
                job=job,
                status=status,
                limit=limit,
            ),
        )

    def ci_checks(
        self,
        project: str,
        app: str,
        ref: str | None = None,
        organization: str | None = None,
    ) -> CiChecks:
        return _as(
            CiChecks,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ci/checks",
                None,
                organization,
                ref=ref,
            ),
        )

    def ci_run(
        self,
        project: str,
        app: str,
        number: int,
        job: str = "",
        organization: str | None = None,
    ) -> CiRunDetail:
        return _as(
            CiRunDetail,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ci/runs/{number}",
                None,
                organization,
                job=job,
            ),
        )

    def ci_queue(
        self, project: str, app: str, organization: str | None = None
    ) -> CiHostActivity:
        return _as(
            CiHostActivity,
            self._call(
                "GET", f"projects/{project}/apps/{app}/ci/queue", None, organization
            ),
        )

    def ci_log(
        self,
        project: str,
        app: str,
        number: int,
        job: str = "",
        start: int = 0,
        node: str | None = None,
        organization: str | None = None,
        tail: bool = False,
        limit: int | None = None,
    ) -> CiLogChunk:
        return _as(
            CiLogChunk,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/ci/runs/{number}/log",
                None,
                organization,
                job=job,
                start=start,
                node=node,
                tail=tail or None,
                limit=limit,
            ),
        )

    def ci_fix_prompt(
        self,
        project: str,
        app: str,
        number: int,
        job: str = "",
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/apps/{app}/ci/runs/{number}/prompt",
            None,
            organization,
            job=job,
        )

        return str((body or {}).get("markdown", ""))

    def ci_hosts(self, organization: str | None = None) -> list[CiHostRow]:
        return _as(list[CiHostRow], self._call("GET", "ci-hosts", None, organization))

    def add_ci_host(
        self,
        kind: str,
        base_url: str,
        token: str,
        username: str = "",
        name: str = "",
        organization: str | None = None,
    ) -> CiHostRow:
        return _as(
            CiHostRow,
            self._call(
                "POST",
                "ci-hosts",
                {
                    "kind": kind,
                    "base_url": base_url,
                    "token": token,
                    "username": username,
                    "name": name,
                },
                organization,
            ),
        )

    def test_ci_host(self, id: str, organization: str | None = None) -> CiHostTest:
        return _as(
            CiHostTest, self._call("POST", f"ci-hosts/{id}/test", None, organization)
        )

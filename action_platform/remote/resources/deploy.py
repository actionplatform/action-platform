"""Deploys, scopes, readiness and the deployments an app recorded."""

from __future__ import annotations

from urllib.parse import quote

from action_platform.remote.resources.base import (
    JOB_WAIT_SECONDS,
    _as,
    _held,
    _or_held,
)
from action_platform.remote.resources.jobs import JobsAPI
from action_platform.remote.schemas import (
    ApprovalHeld,
    DeploymentRow,
    Deployments,
    DeployResult,
    Diagnosis,
    JobQueued,
    NameMove,
    ReadinessQueued,
    ReadinessRow,
    Scopes,
    ScopeTornDown,
)


def _deploy_body(
    stage: str | None,
    dry_run: bool,
    version: str | None,
    target: str | None,
    reason: str | None = None,
    skip_gates: tuple[str, ...] = (),
) -> dict:
    body: dict = {"stage": stage, "dry_run": dry_run, "version": version}

    if target is not None:
        body["target"] = target

    if skip_gates:
        body["skip_gates"] = list(skip_gates)

    return body if reason is None else {**body, "reason": reason}


class DeployAPI(JobsAPI):
    def deploy(
        self,
        id: str,
        stage: str | None = None,
        dry_run: bool = True,
        version: str | None = None,
        wait: float = JOB_WAIT_SECONDS,
        target: str | None = None,
        reason: str | None = None,
        skip_gates: tuple[str, ...] = (),
    ) -> list[DeployResult] | JobQueued:
        """A dry run answers inline; a deploy runs as a job on the platform's worker, followed until it ends or `wait` seconds pass. `target` ships that deploy target alone; `reason` is what a hotfix deployed during a freeze tells its approvers, and why `skip_gates` skips those gates of the target's workflow."""
        if dry_run:
            return _as(
                list[DeployResult],
                self._call(
                    "POST",
                    f"projects/-/apps/{id}/deploy",
                    _deploy_body(stage, True, version, target, reason, skip_gates),
                ),
            )

        queued = self.deploy_later(id, stage, version, target, reason, skip_gates)

        if queued.approval:
            return queued

        return self._followed(queued, list[DeployResult], wait)

    def deploy_later(
        self,
        id: str,
        stage: str | None = None,
        version: str | None = None,
        target: str | None = None,
        reason: str | None = None,
        skip_gates: tuple[str, ...] = (),
    ) -> JobQueued:
        """The deploy as a job on the platform's worker; follow it with `job` and `job_logs`."""
        return self._queue(
            f"projects/-/apps/{id}/deploy",
            _deploy_body(stage, False, version, target, reason, skip_gates),
        )

    def diagnose(self, id: str, stage: str | None = None) -> list[Diagnosis]:
        return _as(
            list[Diagnosis],
            self._call("GET", f"projects/-/apps/{id}/diagnose", stage=stage),
        )

    def scopes(self, project: str, app: str, organization: str | None = None) -> Scopes:
        return _as(
            Scopes,
            self._call(
                "GET", f"projects/{project}/apps/{app}/scopes", None, organization
            ),
        )

    def create_scope(
        self, project: str, app: str, body: dict, organization: str | None = None
    ) -> Scopes | ApprovalHeld:
        return _or_held(
            Scopes,
            self._call(
                "POST", f"projects/{project}/apps/{app}/scopes", body, organization
            ),
        )

    def update_scope(
        self,
        project: str,
        app: str,
        name: str,
        body: dict,
        organization: str | None = None,
    ) -> Scopes | ApprovalHeld:
        return _or_held(
            Scopes,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/scopes/{name}",
                body,
                organization,
            ),
        )

    def delete_scope(
        self, project: str, app: str, name: str, organization: str | None = None
    ) -> Scopes | ApprovalHeld:
        held = _held(
            self._call(
                "DELETE",
                f"projects/{project}/apps/{app}/scopes/{name}",
                None,
                organization,
            )
        )

        return held or self.scopes(project, app, organization)

    def destroy_scope(
        self,
        project: str,
        app: str,
        scope: str,
        target: str | None = None,
        wait: float = JOB_WAIT_SECONDS,
    ) -> ScopeTornDown | JobQueued:
        """What `scope` runs torn down on the platform's worker — every deploy target serving it, or `target` — followed until it ends or `wait` seconds pass. Since 0.83.0 of the API."""
        queued = self._queue(
            f"projects/{project}/apps/{app}/scopes/{quote(scope, safe='')}/destroy",
            {"target": target} if target else {},
        )

        return self._followed(queued, ScopeTornDown, wait)

    def readiness(
        self, project: str, app: str, tag: str, organization: str | None = None
    ) -> list[ReadinessRow]:
        return _as(
            list[ReadinessRow],
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/releases/{tag}/readiness",
                None,
                organization,
            ),
        )

    def readiness_fix_prompt(
        self,
        project: str,
        app: str,
        tag: str,
        stage: str | None = None,
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/apps/{app}/releases/{tag}/readiness/prompt",
            None,
            organization,
            stage=stage,
        )

        return str((body or {}).get("markdown", ""))

    def check_readiness(
        self,
        project: str,
        app: str,
        tag: str,
        stage: str | None = None,
        organization: str | None = None,
    ) -> ReadinessQueued:
        return _as(
            ReadinessQueued,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/releases/{tag}/readiness",
                {"stage": stage},
                organization,
            ),
        )

    def deployments(
        self,
        project: str,
        app: str,
        limit: int | None = None,
        stage: str | None = None,
        target: str | None = None,
    ) -> Deployments:
        return _as(
            Deployments,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/deployments",
                limit=limit,
                stage=stage,
                target=target,
            ),
        )

    def deploy_fix_prompt(
        self,
        project: str,
        app: str,
        deployment: str,
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/apps/{app}/deployments/{deployment}/prompt",
            None,
            organization,
        )

        return str((body or {}).get("markdown", ""))

    def sync_deployments(
        self,
        project: str,
        app: str,
        limit: int | None = None,
        stage: str | None = None,
        target: str | None = None,
    ) -> Deployments:
        return _as(
            Deployments,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/deployments/sync",
                limit=limit,
                stage=stage,
                target=target,
            ),
        )

    def record_deployment(
        self,
        project: str,
        app: str,
        target: str,
        version: str,
        stage: str | None = None,
        url: str | None = None,
        sha: str | None = None,
        ok: bool = True,
    ) -> DeploymentRow:
        return _as(
            DeploymentRow,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/deployments",
                {
                    "target": target,
                    "version": version,
                    "stage": stage,
                    "url": url,
                    "sha": sha,
                    "ok": ok,
                },
            ),
        )

    def rollback_prompt(
        self,
        project: str,
        app: str,
        target: str,
        stage: str | None = None,
        organization: str | None = None,
    ) -> str:
        body = self._call(
            "GET",
            f"projects/{project}/apps/{app}/deploy-targets/{quote(target, safe='/')}/rollback-prompt",
            None,
            organization,
            stage=stage,
        )

        return str((body or {}).get("markdown", ""))

    def migrate_name(
        self,
        project: str,
        app: str,
        target: str,
        scope: str,
        dry_run: bool = True,
        wait: float = JOB_WAIT_SECONDS,
    ) -> NameMove:
        """Migrate name of `scope`: a dry run answers the plan; otherwise the migration runs as a job on the worker, followed until it ends or `wait` seconds pass."""
        answer = _as(
            NameMove,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/deploy-targets/{quote(target, safe='/')}/migrate-name",
                {"scope": scope, "dry_run": dry_run},
            ),
        )

        if dry_run or answer.job is None:
            return answer

        queued = JobQueued(job=answer.job, poll=answer.poll or "", status=answer.status)
        followed = self._followed(queued, NameMove, wait)

        return (
            answer.model_copy(update={"status": followed.status})
            if isinstance(followed, JobQueued)
            else followed
        )

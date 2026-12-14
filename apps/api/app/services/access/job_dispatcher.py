"""Calls that leave the request: every sync, push, release, deploy and merge that is not a dry run becomes a job, and the code-host import after a call always does."""

from __future__ import annotations

import re
from typing import Any

from pydantic import TypeAdapter, ValidationError

from app.core.db.models import App, Organization
from app.core.errors import Conflict, Invalid
from app.schemas import PushBranchRequest
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.jobs import JobQueue
from app.services.jobs.kinds import Kind

WAITS_FOR_SOMEONE = ("paused", "awaiting_approval")
ASYNC_PATH = re.compile(r"^apps/([^/]+)/(sync|push|release|deploy|merge)$")


def dry_run(body: dict[str, Any]) -> bool:
    """A release, deploy or merge preview, read as the request model reads it: it answers inline and leaves no job; both default to one when `dry_run` is missing."""
    try:
        return TypeAdapter(bool).validate_python(body.get("dry_run", True))
    except ValidationError as e:
        raise Invalid("dry_run must be true or false") from e


def pushable(body: dict[str, Any]) -> None:
    """A push names its branch and carries its bundle before it is queued, so a malformed one is refused on the request instead of failing on the worker."""
    try:
        PushBranchRequest.model_validate(body)
    except ValidationError as e:
        raise Invalid(
            "a push needs `branch` and `bundle` (a base64 git bundle of at most 1.4 MB)"
        ) from e


class JobDispatcher:
    def __init__(self, queue: JobQueue) -> None:
        self.queue = queue

    def _payload(
        self,
        organization: OrganizationRef,
        app: App,
        caller: Caller,
        path: str,
        method: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "path": path,
            "method": method,
            "body": body,
            "registry_id": app.registry_id,
            "organization_id": organization.id,
            "app_id": app.id,
            "user_id": caller.user.id,
            "via": caller.client or ("token" if caller.token_id else "web"),
            "agent": caller.token_id is not None,
        }

    def job_for(
        self,
        organization: Organization | None,
        app: App | None,
        caller: Caller,
        path: str,
        method: str,
        body: dict[str, Any] | None,
    ) -> str | None:
        """The job a sync, push, release, deploy or merge becomes; None for every other call and for a dry run, which runs inline."""
        queued = ASYNC_PATH.match(path)

        if not (
            body is not None and queued and app is not None and organization is not None
        ):
            return None

        if queued.group(2) in (Kind.RELEASE, Kind.DEPLOY, Kind.MERGE) and dry_run(body):
            return None

        kind = Kind(queued.group(2))

        if kind == Kind.PUSH:
            pushable(body)

        if kind == Kind.DEPLOY:
            stage = body.get("stage") or ""
            held = self.queue.held_rollout(app.id, stage)

            if held in WAITS_FOR_SOMEONE:
                raise Conflict(
                    f"a deployment to {stage} is {held.replace('_', ' ')}; promote, resume or abort it first"
                )

        job = self.queue.enqueue(
            kind,
            self._payload(
                organization,
                app,
                caller,
                path,
                method,
                {k: v for k, v in body.items() if k != "credentials"},
            ),
            organization_id=organization.id,
            app_id=app.id,
            dedupe_key=dedupe_key(kind, body),
        )

        return job.id

    def run_payload(
        self,
        organization: OrganizationRef,
        app: App,
        caller: Caller,
        path: str,
        method: str,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """The job a held call becomes once approved: what was asked, with dry_run false."""
        return self._payload(
            organization,
            app,
            caller,
            path,
            method,
            {
                **{k: v for k, v in body.items() if k != "credentials"},
                "dry_run": False,
            },
        )

    def held(self, kind: str, payload: dict[str, Any], approval: str) -> str:
        """The dry run of a held call, queued as its job: it shows the approvers what will run and opens `approval`."""
        job = self.queue.enqueue(
            kind,
            {
                **payload,
                "body": {**payload["body"], "dry_run": True},
                "approval": approval,
            },
            organization_id=payload["organization_id"],
            app_id=payload["app_id"],
        )

        return job.id

    def audit(
        self,
        organization: OrganizationRef,
        app: App,
        caller: Caller,
        kind: str,
        path: str,
        method: str,
        body: dict[str, Any],
        result: Any,
    ) -> str:
        """The record of a call that ran inline — who, on which app, what was asked and what came back — in the jobs a release or deploy leaves."""
        job = self.queue.record(
            kind,
            self._payload(
                organization,
                app,
                caller,
                path,
                method,
                {k: v for k, v in body.items() if k != "credentials"},
            ),
            result,
            organization_id=organization.id,
            app_id=app.id,
        )

        return job.id

    def destroy_app(
        self, organization: OrganizationRef, app: App, caller: Caller, repository: bool
    ) -> str:
        """Tear the app's stacks down on the worker, then remove the app — the deletion the web asks for with cloud cleanup."""
        job = self.queue.enqueue(
            Kind.DESTROY,
            self._payload(
                organization,
                app,
                caller,
                f"apps/{app.registry_id}/destroy",
                "POST",
                {"repository": repository},
            ),
            organization_id=organization.id,
            app_id=app.id,
            dedupe_key=Kind.DESTROY,
        )

        return job.id

    def destroy_scope(
        self,
        organization: OrganizationRef,
        app: App,
        caller: Caller,
        scope: str,
        target: str | None,
    ) -> str:
        """Tear down what `scope` runs on the worker — every deploy target serving it, or `target` — the scope itself kept; refused while a deploy to it runs or holds it."""
        if (
            self.queue.live_deploy(app.id, scope) is not None
            or self.queue.held_rollout(app.id, scope) is not None
        ):
            raise Conflict(
                f"a deploy to {scope} is running or holds it; let it finish or abort it first"
            )

        job = self.queue.enqueue(
            Kind.DESTROY_SCOPE,
            self._payload(
                organization,
                app,
                caller,
                f"apps/{app.registry_id}/scopes/{scope}/destroy",
                "POST",
                {"stage": scope, **({"target": target} if target else {})},
            ),
            organization_id=organization.id,
            app_id=app.id,
            dedupe_key=f"{Kind.DESTROY_SCOPE}:{scope}:{target or ''}",
        )

        return job.id

    def migrate_name(
        self, organization: OrganizationRef, app: App, caller: Caller, scope: str
    ) -> str:
        """Migrate name of `scope` on the worker; refused while a deployment run step by step holds the scope for someone."""
        held = self.queue.held_rollout(app.id, scope)

        if held in WAITS_FOR_SOMEONE:
            raise Conflict(
                f"a deployment to {scope} is {held.replace('_', ' ')}; promote, resume or abort it first"
            )

        job = self.queue.enqueue(
            Kind.MIGRATE_NAME,
            self._payload(
                organization,
                app,
                caller,
                f"apps/{app.registry_id}/migrate-name",
                "POST",
                {"stage": scope, "dry_run": False},
            ),
            organization_id=organization.id,
            app_id=app.id,
            dedupe_key=f"{Kind.MIGRATE_NAME}:{scope}",
        )

        return job.id

    def destroy_project(
        self,
        organization: OrganizationRef,
        project: Any,
        caller: Caller,
        repository: bool,
    ) -> str:
        """Every app's stacks down on the worker, then the project off the platform."""
        job = self.queue.enqueue(
            Kind.DESTROY_PROJECT,
            {
                "path": f"projects/{project.id}/destroy",
                "method": "POST",
                "body": {"repository": repository},
                "registry_id": "",
                "organization_id": organization.id,
                "project_id": project.id,
                "user_id": caller.user.id,
            },
            organization_id=organization.id,
            dedupe_key=f"destroy_project:{project.id}",
        )

        return job.id

    def destroy_organization(
        self,
        organization: OrganizationRef,
        caller: Caller,
        repository: bool,
        confirm: str,
    ) -> str:
        """Every app's stacks down on the worker, then the organization and everything it owned off the platform."""
        job = self.queue.enqueue(
            Kind.DESTROY_ORGANIZATION,
            {
                "path": f"organizations/{organization.id}/destroy",
                "method": "DELETE",
                "body": {"repository": repository, "confirm": confirm},
                "registry_id": "",
                "organization_id": organization.id,
                "user_id": caller.user.id,
            },
            organization_id=organization.id,
            dedupe_key=f"destroy_organization:{organization.id}",
        )

        return job.id

    def import_later(
        self,
        organization: Organization,
        app: App,
        caller: Caller,
        path: str,
        method: str,
    ) -> None:
        """Releases and pull requests are copied from the code host by the worker after the answer went out — never on the request's clock."""
        self.queue.enqueue(
            Kind.IMPORT,
            self._payload(organization, app, caller, path, method, {}),
            organization_id=organization.id,
            app_id=app.id,
            dedupe_key=Kind.IMPORT,
        )


def dedupe_key(kind: Kind, body: dict[str, Any]) -> str | None:
    """The key a live job of the same call is joined under: one sync per app, one release per app, component, branch, level and dry run."""
    if kind == Kind.SYNC:
        return f"{kind}:reset" if body.get("reset") else kind

    if kind == Kind.RELEASE:
        parts = [
            kind,
            body.get("component") or "",
            body.get("branch") or "",
            body.get("level") or "",
            "dry" if dry_run(body) else "real",
        ]

        return ":".join(str(p) for p in parts)[:255]

    return None

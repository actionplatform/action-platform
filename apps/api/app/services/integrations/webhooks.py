"""Deliveries from the code host: verified against the host's secret, matched to the app by repository, turned into a sync job."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any

from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.models import App, SourceHost
from app.core.errors import Forbidden, NotFound
from app.core.shared.clock import now
from app.core.shared.urls import GitUrl
from app.repositories.projects import ProjectsRepository, archived_app
from app.repositories.workspace.registry import Registry
from app.services.activity.back_merge import BackMergeWatch
from app.services.ai_fix.watch import CI_EVENTS, AiFixWatch
from app.services.configuration.change_runs import ChangeRunWatch
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.hosts.installation_events import (
    INSTALLATION_EVENTS,
    InstallationEvents,
)
from app.services.jobs import JobQueue
from app.services.jobs.kinds import Kind
from app.services.jobs.queue import SCHEDULED
from app.services.projects.sync_sweep import webhook_seen

GITHUB_EVENTS = {"push", "pull_request", "release", "workflow_run", "create", "delete"}
GITLAB_EVENTS = {
    "Push Hook",
    "Tag Push Hook",
    "Merge Request Hook",
    "Release Hook",
    "Pipeline Hook",
}
BITBUCKET_EVENTS = {
    "repo:push",
    "pullrequest:created",
    "pullrequest:updated",
    "pullrequest:fulfilled",
    "pullrequest:rejected",
}


@dataclass
class Delivery:
    kind: str
    event: str
    repo: str | None
    accepted: bool


class Webhooks:
    def __init__(
        self,
        db: DbSession,
        sealer: Sealer | None,
        registry: Registry,
        queue: JobQueue,
    ) -> None:
        self.db = db
        self.directory = IntegrationsDirectory(db, sealer)
        self.projects = ProjectsRepository(db, sealer)
        self.registry = registry
        self.queue = queue

    def receive(
        self, host_id: str, headers: dict[str, str], body: bytes
    ) -> dict[str, Any]:
        host = self.directory.host_by_id(host_id)

        if host is None or not host.webhook_secret_encrypted:
            raise NotFound("no webhook for this host")

        secret = self.directory.webhook_secret(host.organization_id, host.id)
        self._verify(host.kind, secret or "", headers, body)
        delivery = self._parse(host.kind, headers, body)

        return self._queue(delivery, host.organization_id)

    def receive_app(self, headers: dict[str, str], body: bytes) -> dict[str, Any]:
        """A delivery from an organization's GitHub App: the app id GitHub sends names the organizations that keep that app, the signature picks those whose secret it matches, and the repository finds their apps on a GitHub host."""
        app_id = headers.get("x-github-hook-installation-target-id") or None
        secrets = self.directory.app_webhook_secrets("github", app_id)

        if not secrets:
            raise NotFound("no webhook for this GitHub App")

        signed = frozenset(
            organization_id
            for organization_id, accepted in secrets.items()
            if self._signed_by_any("github", accepted, headers, body)
        )

        if not signed:
            raise Forbidden("webhook signature does not match")

        event = headers.get("x-github-event", "")

        if event in INSTALLATION_EVENTS:
            if InstallationEvents(self.directory).received(signed, event, body):
                self.db.commit()

            return {"event": event, "repo": None, "queued": []}

        return self._queue(self._parse("github", headers, body), signed)

    def _queue(
        self, delivery: Delivery, organizations: str | frozenset[str]
    ) -> dict[str, Any]:
        ci = delivery.event in CI_EVENTS

        if not (delivery.accepted or ci) or not delivery.repo:
            return {"event": delivery.event, "repo": delivery.repo, "queued": []}

        queued = []
        at = now()
        apps = self._apps_for(organizations, delivery.repo, delivery.kind)

        if ci:
            AiFixWatch(self.queue.database, self.queue).delivered(
                delivery.event, [app.id for app, _ in apps]
            )
            ChangeRunWatch(self.queue.database, self.queue).delivered(
                [app.id for app, _ in apps]
            )

        BackMergeWatch(self.queue.database, self.queue).delivered(
            delivery.event, [app.id for app, _ in apps]
        )

        if not delivery.accepted:
            return {"event": delivery.event, "repo": delivery.repo, "queued": []}

        for app, org in apps:
            webhook_seen(app, at)
            self.db.commit()
            job = self.queue.enqueue(
                Kind.SYNC,
                {
                    "path": f"apps/{app.registry_id}/sync",
                    "method": "POST",
                    "body": {},
                    "registry_id": app.registry_id,
                    "organization_id": org,
                    "app_id": app.id,
                    "user_id": None,
                    "webhook": {"kind": delivery.kind, "event": delivery.event},
                },
                organization_id=org,
                app_id=app.id,
                dedupe_key="sync",
                priority=SCHEDULED,
            )
            queued.append(job.id)

        return {"event": delivery.event, "repo": delivery.repo, "queued": queued}

    @classmethod
    def _verify(
        cls, kind: str, secret: str, headers: dict[str, str], body: bytes
    ) -> None:
        if not secret:
            raise Forbidden("this host has no webhook secret; set one in Settings")

        if kind not in ("github", "gitlab", "bitbucket"):
            raise Forbidden("this host kind does not deliver webhooks")

        if not cls._signed(kind, secret, headers, body):
            raise Forbidden("webhook signature does not match")

    @classmethod
    def _signed_by_any(
        cls, kind: str, secrets: list[str], headers: dict[str, str], body: bytes
    ) -> bool:
        matches = [
            cls._signed(kind, secret, headers, body) for secret in secrets if secret
        ]

        return any(matches)

    @staticmethod
    def _signed(kind: str, secret: str, headers: dict[str, str], body: bytes) -> bool:
        if kind == "github":
            given = headers.get("x-hub-signature-256", "")
            expected = (
                "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
            )
        elif kind == "gitlab":
            given = headers.get("x-gitlab-token", "")
            expected = secret
        elif kind == "bitbucket":
            given = headers.get("x-hub-signature", "")
            expected = (
                "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
            )
        else:
            return False

        return bool(given) and hmac.compare_digest(given, expected)

    @staticmethod
    def _parse(kind: str, headers: dict[str, str], body: bytes) -> Delivery:
        try:
            payload = json.loads(body or b"{}")
        except ValueError:
            payload = {}

        if kind == "github":
            event = headers.get("x-github-event", "")
            repo = (payload.get("repository") or {}).get("full_name")

            return Delivery(kind, event, repo, event in GITHUB_EVENTS)

        if kind == "gitlab":
            event = headers.get("x-gitlab-event", "")
            repo = (payload.get("project") or {}).get("path_with_namespace")

            return Delivery(kind, event, repo, event in GITLAB_EVENTS)

        event = headers.get("x-event-key", "")
        repo = (payload.get("repository") or {}).get("full_name")

        return Delivery(kind, event, repo, event in BITBUCKET_EVENTS)

    def _apps_for(
        self, organizations: str | frozenset[str], repo: str, kind: str
    ) -> list[tuple[App, str]]:
        """The apps of `repo`: in the host's organization (a str), or on a host of `kind` in any of `organizations`."""
        wanted = repo.lower().removesuffix(".git")
        matches = []

        for entry in self.registry.list():
            found = GitUrl(entry.url).repo if entry.url else None

            if not found or found.lower() != wanted:
                continue

            pair = self.projects.app_by_registry_id(entry.id)

            if pair is None:
                continue

            app, project = pair

            if archived_app(app, project):
                continue

            if isinstance(organizations, str):
                if project.organization_id == organizations:
                    matches.append((app, organizations))
            elif project.organization_id in organizations and self._hosted_on(
                app, kind
            ):
                matches.append((app, project.organization_id))

        return matches

    def _hosted_on(self, app: App, kind: str) -> bool:
        host = (
            self.db.get(SourceHost, app.source_host_id) if app.source_host_id else None
        )

        return host is not None and host.kind == kind


__all__ = ["Delivery", "Webhooks"]

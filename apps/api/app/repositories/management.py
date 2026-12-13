"""The rows the management dashboard reads for a set of apps: production deployments, releases, pull requests, CI runs, findings, Fix with AI runs, adoption, protection and what the snapshots say."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import (
    AiFixRun,
    App,
    AppAdoption,
    AppConfig,
    AppProtection,
    AppSnapshot,
    CiHost,
    CiRun,
    Deployment,
    Project,
    PullRequest,
    RegistryEntry,
    Release,
    Scope,
    SourceHost,
    Team,
    VulnerabilityFinding,
)
from app.repositories.projects.archived import active_apps

ACTIVE_FIX = ("queued", "running", "waiting_ci")
SECURITY_FIX = "security_fix_ai"
EMBEDDED_CI = {
    "github": "github_actions",
    "gitlab": "gitlab_ci",
    "bitbucket": "bitbucket_pipelines",
}


class ManagementReads:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def apps(self, project_ids: Sequence[str]) -> list[tuple[App, Project]]:
        if not project_ids:
            return []

        return [
            (a, p)
            for a, p in self.db.execute(
                select(App, Project)
                .join(Project, Project.id == App.project_id)
                .where(Project.id.in_(list(project_ids)), active_apps())
                .order_by(Project.name, App.name)
            )
        ]

    def teams(self, organization_id: str) -> dict[str, str]:
        return {
            t.id: t.name
            for t in self.db.scalars(
                select(Team).where(Team.organization_id == organization_id)
            )
        }

    def declared_scopes(self, app_ids: Sequence[str]) -> list[Scope]:
        if not app_ids:
            return []

        return list(
            self.db.scalars(select(Scope).where(Scope.app_id.in_(list(app_ids))))
        )

    def deployments(self, app_ids: Sequence[str], since: datetime) -> list[Deployment]:
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(Deployment).where(
                    Deployment.app_id.in_(list(app_ids)),
                    func.coalesce(Deployment.finished_at, Deployment.started_at)
                    >= since,
                )
            )
        )

    def deployments_of(self, release_ids: Sequence[str]) -> list[Deployment]:
        if not release_ids:
            return []

        return list(
            self.db.scalars(
                select(Deployment).where(Deployment.release_id.in_(list(release_ids)))
            )
        )

    def releases(self, app_ids: Sequence[str]) -> list[Release]:
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(Release).where(
                    Release.app_id.in_(list(app_ids)), Release.published_at.is_not(None)
                )
            )
        )

    def pull_requests(
        self, app_ids: Sequence[str], since: datetime
    ) -> list[PullRequest]:
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(PullRequest).where(
                    PullRequest.app_id.in_(list(app_ids)),
                    or_(PullRequest.state == "open", PullRequest.merged_at >= since),
                )
            )
        )

    def ci_runs(self, app_ids: Sequence[str], since: datetime) -> list[CiRun]:
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(CiRun).where(
                    CiRun.app_id.in_(list(app_ids)), CiRun.started_at >= since
                )
            )
        )

    def findings(
        self, app_ids: Sequence[str], since: datetime
    ) -> list[VulnerabilityFinding]:
        """Every finding still open, and those fixed since `since`."""
        if not app_ids:
            return []

        return list(
            self.db.scalars(
                select(VulnerabilityFinding).where(
                    VulnerabilityFinding.app_id.in_(list(app_ids)),
                    or_(
                        VulnerabilityFinding.fixed_at.is_(None),
                        VulnerabilityFinding.fixed_at >= since,
                    ),
                )
            )
        )

    def fixing(self, app_ids: Sequence[str]) -> set[str]:
        """The apps a security Fix with AI run is working on now."""
        if not app_ids:
            return set()

        return set(
            self.db.scalars(
                select(AiFixRun.app_id).where(
                    AiFixRun.app_id.in_(list(app_ids)),
                    AiFixRun.kind == SECURITY_FIX,
                    AiFixRun.status.in_(ACTIVE_FIX),
                )
            )
        )

    def adoption(self, app_ids: Sequence[str]) -> dict[str, str]:
        if not app_ids:
            return {}

        return {
            r.app_id: r.state
            for r in self.db.scalars(
                select(AppAdoption).where(AppAdoption.app_id.in_(list(app_ids)))
            )
        }

    def manifests(self, registry_ids: Sequence[str]) -> set[str]:
        """The registry entries whose repository had a platform.toml when last read."""
        if not registry_ids:
            return set()

        return set(
            self.db.scalars(
                select(AppConfig.registry_id).where(
                    AppConfig.registry_id.in_(list(registry_ids)),
                    AppConfig.file_hash.is_not(None),
                )
            )
        )

    def protection(self, app_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        if not app_ids:
            return {}

        out = {}

        for r in self.db.scalars(
            select(AppProtection).where(AppProtection.app_id.in_(list(app_ids)))
        ):
            try:
                state = json.loads(r.state or "{}")
            except ValueError:
                state = {}

            out[r.app_id] = state if isinstance(state, dict) else {}

        return out

    def default_branches(self, registry_ids: Sequence[str]) -> dict[str, str]:
        if not registry_ids:
            return {}

        return {
            r.id: r.default_branch
            for r in self.db.scalars(
                select(RegistryEntry).where(RegistryEntry.id.in_(list(registry_ids)))
            )
        }

    def snapshots(self, registry_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        if not registry_ids:
            return {}

        out = {}

        for r in self.db.scalars(
            select(AppSnapshot).where(AppSnapshot.registry_id.in_(list(registry_ids)))
        ):
            try:
                data = json.loads(r.data or "{}")
            except ValueError:
                continue

            if isinstance(data, dict):
                out[r.registry_id] = data

        return out

    def ci_of(self, organization_id: str, apps: Sequence[App]) -> dict[str, str | None]:
        """Per app, the CI that builds it: the CI server it is connected to, or the code host's own pipelines; None when neither."""
        servers = {
            h.id: h.kind
            for h in self.db.scalars(
                select(CiHost).where(CiHost.organization_id == organization_id)
            )
        }
        hosts = {
            h.id: h.kind
            for h in self.db.scalars(
                select(SourceHost).where(SourceHost.organization_id == organization_id)
            )
        }

        return {
            a.id: servers.get(a.ci_host_id)
            if a.ci_host_id
            else EMBEDDED_CI.get(hosts.get(a.source_host_id or "", ""))
            for a in apps
        }

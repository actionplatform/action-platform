"""What the platform keeps about one app, counted: what removing it loses and moving it keeps."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.core.db.models import (
    App,
    AppAdoption,
    AppProtection,
    Deployment,
    Job,
    Release,
    ReleaseReadiness,
    Scope,
    SecurityScan,
    VulnerabilityFinding,
)
from app.repositories.base import DirectoryBase


class AppFootprint(DirectoryBase):
    def of(self, app: App) -> dict[str, Any]:
        def count(model: Any) -> int:
            return int(
                self.db.scalar(
                    select(func.count())
                    .select_from(model)
                    .where(model.app_id == app.id)
                )
                or 0
            )

        readiness = self.db.scalar(
            select(func.count())
            .select_from(ReleaseReadiness)
            .join(Release, Release.id == ReleaseReadiness.release_id)
            .where(Release.app_id == app.id)
        )

        return {
            "scopes": count(Scope),
            "deployments": count(Deployment),
            "readiness": int(readiness or 0),
            "vulnerabilities": count(VulnerabilityFinding),
            "scanned": self.db.get(SecurityScan, app.id) is not None,
            "jobs": count(Job),
            "ci_link": bool(app.ci_host_id or app.ci_job),
            "code_host": app.source_host_id is not None,
            "protection": self.db.get(AppProtection, app.id) is not None,
            "adoption": self.db.get(AppAdoption, app.id) is not None,
        }

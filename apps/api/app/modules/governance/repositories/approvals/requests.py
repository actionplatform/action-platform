from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import (
    App,
    AppConfig,
    AppSnapshot,
    Deployment,
    Organization,
    Project,
    PullRequest,
    Release,
    ReleaseReadiness,
    Scope,
    Team,
    TeamMember,
    User,
)
from app.core.db.models.deployments import SHIPPED_STATUSES
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.modules.governance.models import (
    ApprovalDecision,
    ApprovalEvent,
    ApprovalRequest,
)

OPEN = "pending"


def dumps(value: Any) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def loads(value: str | None, default: Any) -> Any:
    try:
        found = json.loads(value or "")
    except ValueError:
        return default

    return found if isinstance(found, type(default)) else default


class RequestStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def create(self, values: dict[str, Any]) -> ApprovalRequest:
        row = ApprovalRequest(id=new_id(), created_at=now(), status=OPEN)

        for key, value in values.items():
            setattr(
                row,
                key,
                dumps(value)
                if key in ("body", "snapshot", "policy", "approvers")
                else value,
            )

        self.db.add(row)
        self.db.flush()

        return row

    def get(self, request_id: str) -> ApprovalRequest | None:
        return self.db.get(ApprovalRequest, request_id)

    def lock(self, request_id: str) -> ApprovalRequest | None:
        return self.db.scalar(
            select(ApprovalRequest)
            .where(ApprovalRequest.id == request_id)
            .with_for_update()
        )

    def for_job(self, job_id: str | None) -> ApprovalRequest | None:
        if not job_id:
            return None

        return self.db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.job_id == job_id)
            .order_by(ApprovalRequest.created_at.desc())
            .limit(1)
        ).first()

    def of_organization(
        self,
        organization_id: str,
        statuses: tuple[str, ...] | None = None,
        project_ids: list[str] | None = None,
        kind: str | None = None,
        limit: int = 500,
        unbound: bool = False,
    ) -> list[ApprovalRequest]:
        """`unbound` adds the requests on no project (a change to a team) to those on `project_ids`."""
        query = select(ApprovalRequest).where(
            ApprovalRequest.organization_id == organization_id
        )

        if statuses:
            query = query.where(ApprovalRequest.status.in_(statuses))

        if project_ids is not None and unbound:
            query = query.where(
                or_(
                    ApprovalRequest.project_id.in_(project_ids),
                    ApprovalRequest.project_id.is_(None),
                )
            )
        elif project_ids is not None:
            query = query.where(ApprovalRequest.project_id.in_(project_ids))

        if kind:
            query = query.where(ApprovalRequest.kind == kind)

        return list(
            self.db.scalars(
                query.order_by(ApprovalRequest.created_at.desc()).limit(limit)
            )
        )

    def open(self, limit: int = 500) -> list[ApprovalRequest]:
        return list(
            self.db.scalars(
                select(ApprovalRequest)
                .where(ApprovalRequest.status == OPEN)
                .order_by(ApprovalRequest.expires_at)
                .limit(limit)
            )
        )

    def approved_deploys(
        self, since: datetime, limit: int = 500
    ) -> list[ApprovalRequest]:
        """Approved deploy and rollback requests decided after `since`, with a job."""
        return list(
            self.db.scalars(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.status == "approved",
                    ApprovalRequest.kind.in_(("deploy", "rollback")),
                    ApprovalRequest.decided_at >= since,
                    ApprovalRequest.job_id.is_not(None),
                )
                .order_by(ApprovalRequest.decided_at)
                .limit(limit)
            )
        )

    def decisions(self, request_id: str) -> list[ApprovalDecision]:
        return list(
            self.db.scalars(
                select(ApprovalDecision)
                .where(ApprovalDecision.request_id == request_id)
                .order_by(ApprovalDecision.at)
            )
        )

    def decisions_of(self, request_ids: list[str]) -> dict[str, list[ApprovalDecision]]:
        found: dict[str, list[ApprovalDecision]] = {}

        if not request_ids:
            return found

        for row in self.db.scalars(
            select(ApprovalDecision)
            .where(ApprovalDecision.request_id.in_(request_ids))
            .order_by(ApprovalDecision.at)
        ):
            found.setdefault(row.request_id, []).append(row)

        return found

    def decide(
        self,
        request_id: str,
        user_id: str,
        name: str | None,
        decision: str,
        note: str | None,
        via: str | None,
    ) -> ApprovalDecision:
        row = ApprovalDecision(
            id=new_id(),
            request_id=request_id,
            user_id=user_id,
            name=name,
            decision=decision,
            note=note,
            via=via,
            at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    def settle(
        self, row: ApprovalRequest, status: str, reason: str | None = None
    ) -> None:
        row.status = status
        row.decided_at = now()

        if reason:
            row.reason = reason[:2000]

        self.db.flush()

    def event(
        self, row: ApprovalRequest, kind: str, payload: dict[str, Any]
    ) -> ApprovalEvent:
        found = ApprovalEvent(
            id=new_id(),
            organization_id=row.organization_id,
            request_id=row.id,
            kind=kind,
            payload=dumps(payload),
            at=now(),
        )
        self.db.add(found)
        self.db.flush()

        return found

    def get_event(self, event_id: str) -> ApprovalEvent | None:
        return self.db.get(ApprovalEvent, event_id)

    def events(self, request_id: str) -> list[ApprovalEvent]:
        return list(
            self.db.scalars(
                select(ApprovalEvent)
                .where(ApprovalEvent.request_id == request_id)
                .order_by(ApprovalEvent.at)
            )
        )

    def organization(self, organization_id: str) -> Organization | None:
        return self.db.get(Organization, organization_id)

    def users(self, user_ids: list[str]) -> list[User]:
        if not user_ids:
            return []

        return list(self.db.scalars(select(User).where(User.id.in_(user_ids))))

    def update_snapshot(self, row: ApprovalRequest, snapshot: dict[str, Any]) -> None:
        row.snapshot = dumps(snapshot)
        self.db.flush()

    def app(self, app_id: str | None) -> App | None:
        return self.db.get(App, app_id) if app_id else None

    def project(self, project_id: str | None) -> Project | None:
        return self.db.get(Project, project_id) if project_id else None

    def user(self, user_id: str | None) -> User | None:
        return self.db.get(User, user_id) if user_id else None

    def job_of_deployment(self, deployment_id: str) -> str | None:
        found = self.db.get(Deployment, deployment_id)

        return found.job_id if found is not None else None

    def deployments_of_job(self, job_id: str | None) -> list[Deployment]:
        if not job_id:
            return []

        return list(
            self.db.scalars(
                select(Deployment)
                .where(Deployment.job_id == job_id)
                .order_by(Deployment.target)
            )
        )

    def live_version(self, app_id: str, stage: str) -> str | None:
        """The version the newest successful deployment of the app left on `stage`."""
        return self.db.scalars(
            select(Deployment.version)
            .where(
                Deployment.app_id == app_id,
                Deployment.stage == stage,
                Deployment.status.in_(SHIPPED_STATUSES),
            )
            .order_by(Deployment.finished_at.desc(), Deployment.started_at.desc())
            .limit(1)
        ).first()

    def release(self, app_id: str, version: str) -> Release | None:
        bare = version.lstrip("v")

        return self.db.scalars(
            select(Release)
            .where(
                Release.app_id == app_id,
                Release.tag.in_((version, bare, f"v{bare}")),
            )
            .limit(1)
        ).first()

    def newest_release(self, app_id: str, component: str) -> str | None:
        return self.db.scalars(
            select(Release.tag)
            .where(Release.app_id == app_id, Release.component == component)
            .order_by(Release.published_at.desc(), Release.synced_at.desc())
            .limit(1)
        ).first()

    def readiness(self, release_id: str, stage: str) -> ReleaseReadiness | None:
        return self.db.scalar(
            select(ReleaseReadiness).where(
                ReleaseReadiness.release_id == release_id,
                ReleaseReadiness.stage == stage,
            )
        )

    def team(self, organization_id: str, team_id: str | None) -> Team | None:
        if not team_id:
            return None

        return self.db.scalar(
            select(Team).where(
                Team.id == team_id, Team.organization_id == organization_id
            )
        )

    def team_role(self, team_id: str, user_id: str) -> str | None:
        return self.db.scalars(
            select(TeamMember.role)
            .where(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
            .limit(1)
        ).first()

    def scope_of(self, app_id: str, name: str) -> dict[str, str] | None:
        row = self.db.scalar(
            select(Scope).where(Scope.app_id == app_id, Scope.name == name)
        )

        if row is None:
            return None

        return {"name": row.name, "kind": row.kind, "criticality": row.criticality}

    def config_of(self, registry_id: str) -> dict:
        """The app's stored configuration, as the configuration store keeps it."""
        row = self.db.get(AppConfig, registry_id)

        return loads(row.data, {}) if row is not None else {}

    def pull_base(self, app_id: str, number: int) -> str | None:
        """The branch an imported pull request of the app targets."""
        return self.db.scalars(
            select(PullRequest.base)
            .where(PullRequest.app_id == app_id, PullRequest.number == number)
            .limit(1)
        ).first()

    def branch_sha(self, registry_id: str, branch: str, since: datetime) -> str | None:
        """The short sha the app's snapshot saw at the tip of `branch`, when it was taken after `since`."""
        row = self.db.get(AppSnapshot, registry_id)

        if row is None or row.taken_at < since:
            return None

        branches = loads(row.data, {}).get("branches")

        for found in branches if isinstance(branches, list) else []:
            if isinstance(found, dict) and found.get("name") == branch:
                return str(found.get("sha") or "") or None

        return None

    def head(self, registry_id: str) -> str | None:
        """The newest commit of the app's branch, as its last snapshot saw it."""
        row = self.db.get(AppSnapshot, registry_id)
        commits = loads(row.data, {}).get("commits") if row is not None else None

        if not isinstance(commits, list) or not commits:
            return None

        first = commits[0]

        return str(first.get("sha") or "") or None if isinstance(first, dict) else None

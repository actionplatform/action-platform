"""The organization's audit trail: invitations, imports, members added, given another role, leaving or removed, team changes, the default branch protection, approved requests run and hub versions published, yanked or installed, and runtime tokens read from a new address, issued on a deploy, rotated by the next one or discarded when it failed, and GitHub App webhook secrets rotated, and a project's live sharing or agent session visibility changed, each with who did it."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from app.core.db import DbSession
from app.repositories.organization.audit import AuditEvents, payload_of
from app.schemas.common import Page, page_bounds
from app.schemas.organization import AuditEventRow


class AuditKind(StrEnum):
    INVITATION_CREATED = "invitation.created"
    INVITATION_ACCEPTED = "invitation.accepted"
    INVITATION_CANCELLED = "invitation.cancelled"
    ORGANIZATION_IMPORTED = "organization.imported"
    MEMBER_ADDED = "member.added"
    MEMBER_ROLE_CHANGED = "member.role_changed"
    MEMBER_REMOVED = "member.removed"
    MEMBER_LEFT = "member.left"
    TEAM_UPDATED = "team.updated"
    TEAM_DELETED = "team.deleted"
    TEAM_MEMBER_ADDED = "team.member_added"
    TEAM_MEMBER_REMOVED = "team.member_removed"
    TEAM_MEMBER_ROLE_CHANGED = "team.member_role_changed"
    PROTECTION_DEFAULT_CHANGED = "protection.default_changed"
    REPO_SETTINGS_DEFAULT_CHANGED = "repo_settings.default_changed"
    APPROVAL_EXECUTED = "approval.executed"
    HUB_PUBLISHED = "hub.published"
    HUB_YANKED = "hub.yanked"
    HUB_INSTALLED = "hub.installed"
    RUNTIME_TOKEN_NEW_ADDRESS = "runtime_token.new_address"
    RUNTIME_TOKEN_ISSUED_ON_DEPLOY = "runtime_token.issued_on_deploy"
    RUNTIME_TOKEN_ROTATED = "runtime_token.rotated"
    RUNTIME_TOKEN_DISCARDED = "runtime_token.discarded"
    WEBHOOK_SECRET_ROTATED = "webhook_secret.rotated"
    LIVE_SETTINGS_CHANGED = "live.settings_changed"
    AGENT_SETTINGS_CHANGED = "agent.settings_changed"


class AuditTrail:
    def __init__(self, db: DbSession) -> None:
        self.events = AuditEvents(db)

    def record(
        self,
        organization_id: str,
        kind: AuditKind,
        actor_id: str | None,
        subject: str,
        **payload: Any,
    ) -> None:
        self.events.add(
            organization_id,
            kind.value,
            actor_id,
            subject,
            {k: v for k, v in payload.items() if v is not None},
        )

    def page(self, organization_id: str, page: int, per: int) -> Page[AuditEventRow]:
        page, per, offset = page_bounds(page, per)
        rows, total = self.events.page_of(organization_id, offset, per)

        return Page(
            items=[
                AuditEventRow(
                    id=row.id,
                    kind=row.kind,
                    actor_id=row.actor_id,
                    actor=row.actor,
                    subject=row.subject,
                    payload=payload_of(row),
                    at=row.at,
                )
                for row in rows
            ],
            total=total,
            page=page,
            per=per,
        )

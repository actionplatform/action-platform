"""What an organization owned, forgotten before its row goes."""

from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import (
    ApiToken,
    ApiTokenClient,
    AuditEvent,
    CiHost,
    Invitation,
    Job,
    JobLog,
    Member,
    OrganizationSetting,
    OrganizationSlugAlias,
    PluginCheck,
    PluginOption,
    Session,
    SourceHost,
    Team,
    TeamMember,
    TemplateSource,
)


class OrganizationRows:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def forget(self, organization_id: str) -> None:
        job_ids = list(
            self.db.scalars(
                select(Job.id).where(Job.organization_id == organization_id)
            )
        )

        if job_ids:
            self.db.execute(delete(JobLog).where(JobLog.job_id.in_(job_ids)))
            self.db.execute(delete(Job).where(Job.id.in_(job_ids)))

        token_ids = list(
            self.db.scalars(
                select(ApiToken.id).where(ApiToken.organization_id == organization_id)
            )
        )

        if token_ids:
            self.db.execute(
                delete(ApiTokenClient).where(ApiTokenClient.token_id.in_(token_ids))
            )
            self.db.execute(delete(ApiToken).where(ApiToken.id.in_(token_ids)))

        team_ids = list(
            self.db.scalars(
                select(Team.id).where(Team.organization_id == organization_id)
            )
        )

        if team_ids:
            self.db.execute(delete(TeamMember).where(TeamMember.team_id.in_(team_ids)))
            self.db.execute(delete(Team).where(Team.id.in_(team_ids)))

        for model in (
            AuditEvent,
            Invitation,
            Member,
            SourceHost,
            CiHost,
            TemplateSource,
            PluginCheck,
            PluginOption,
            OrganizationSetting,
            OrganizationSlugAlias,
        ):
            self.db.execute(
                delete(model).where(model.organization_id == organization_id)
            )

        self.db.execute(
            update(Session)
            .where(Session.active_organization_id == organization_id)
            .values(active_organization_id=None)
        )

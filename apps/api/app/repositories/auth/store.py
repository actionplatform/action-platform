"""Users, their accounts and sessions, device codes, API tokens and verifications: the reads and bulk writes the auth service needs."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import (
    Account,
    ApiToken,
    ApiTokenClient,
    App,
    DeviceCode,
    Invitation,
    Member,
    Organization,
    OrganizationSlugAlias,
    Project,
    Session,
    Team,
    TeamMember,
    User,
    Verification,
)
from app.repositories.base import affected
from app.repositories.organization.invitations import inviter_holds

NAMED: dict[str, type[Organization] | type[Project] | type[App]] = {
    "organization": Organization,
    "project": Project,
    "app": App,
}


class AuthStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def user_count(self) -> int:
        return self.db.scalar(select(func.count()).select_from(User)) or 0

    def organization_count(self) -> int:
        return self.db.scalar(select(func.count()).select_from(Organization)) or 0

    def users_oldest_first(self) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.created_at)))

    def memberships(self) -> list[tuple[Member, Organization]]:
        """Every membership with its organization, by organization name."""
        return [
            (member, organization)
            for member, organization in self.db.execute(
                select(Member, Organization)
                .join(Organization, Organization.id == Member.organization_id)
                .order_by(Organization.name)
            )
        ]

    def user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def account(self, user_id: str, provider: str) -> Account | None:
        return self.db.scalar(
            select(Account).where(
                Account.user_id == user_id, Account.provider_id == provider
            )
        )

    def linked_account(self, provider: str, subject: str) -> Account | None:
        return self.db.scalar(
            select(Account).where(
                Account.provider_id == provider, Account.account_id == subject
            )
        )

    def pending_invitation(self, email: str, moment: datetime) -> Invitation | None:
        return self.db.scalar(
            select(Invitation).where(
                Invitation.email == email,
                Invitation.status == "pending",
                Invitation.expires_at > moment,
            )
        )

    def invitation_holds(self, invitation: Invitation) -> bool:
        """Whether whoever sent `invitation` may still issue it."""
        role = self.db.scalar(
            select(Member.role).where(
                Member.user_id == invitation.inviter_id,
                Member.organization_id == invitation.organization_id,
            )
        )

        return inviter_holds(role, invitation.role)

    def team_roles(self, user_id: str, organization_id: str) -> list[str]:
        return [
            role
            for (role,) in self.db.execute(
                select(TeamMember.role)
                .join(Team, Team.id == TeamMember.team_id)
                .where(
                    TeamMember.user_id == user_id,
                    Team.organization_id == organization_id,
                )
            )
        ]

    def in_team(self, team_id: str, user_id: str) -> bool:
        return (
            self.db.scalar(
                select(TeamMember.id).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == user_id
                )
            )
            is not None
        )

    def project_in(self, organization_id: str, project_id: str) -> Project | None:
        return self.db.scalar(
            select(Project).where(
                Project.id == project_id, Project.organization_id == organization_id
            )
        )

    def app_in(self, project_id: str, app_id: str) -> bool:
        return (
            self.db.scalar(
                select(App.id)
                .join(Project, Project.id == App.project_id)
                .where(App.id == app_id, Project.id == project_id)
            )
            is not None
        )

    def first_organization_of(self, user_id: str) -> str | None:
        return self.db.scalar(
            select(Member.organization_id)
            .where(Member.user_id == user_id)
            .order_by(Member.created_at)
            .limit(1)
        )

    def organization_by_slug(self, slug: str) -> Organization | None:
        return self.db.scalar(select(Organization).where(Organization.slug == slug))

    def organization_by_ref(self, ref: str) -> Organization | None:
        """The organization whose slug or id is `ref`, else the one that went by the slug `ref` before a rename."""
        slug = ref.strip().lower()

        return self.db.scalar(
            select(Organization).where(
                (Organization.slug == slug) | (Organization.id == ref)
            )
        ) or self.db.scalar(
            select(Organization)
            .join(
                OrganizationSlugAlias,
                OrganizationSlugAlias.organization_id == Organization.id,
            )
            .where(OrganizationSlugAlias.slug == slug)
        )

    def device_by_user_code(self, user_code: str) -> DeviceCode | None:
        return self.db.scalar(
            select(DeviceCode).where(DeviceCode.user_code == user_code)
        )

    def device_by_code(self, device_code: str) -> DeviceCode | None:
        return self.db.scalar(
            select(DeviceCode).where(DeviceCode.device_code == device_code)
        )

    def session_by_token(self, token: str) -> Session | None:
        return self.db.scalar(select(Session).where(Session.token == token))

    def live_sessions(self, user_id: str, moment: datetime) -> list[Session]:
        return list(
            self.db.scalars(
                select(Session).where(
                    Session.user_id == user_id, Session.expires_at > moment
                )
            )
        )

    def delete_sessions(self, user_id: str, keep: str | None = None) -> None:
        query = delete(Session).where(Session.user_id == user_id)

        if keep:
            query = query.where(Session.id != keep)

        self.db.execute(query)

    def token_client(self, token_id: str, name: str) -> ApiTokenClient | None:
        return self.db.scalar(
            select(ApiTokenClient).where(
                ApiTokenClient.token_id == token_id, ApiTokenClient.name == name
            )
        )

    def name_of(self, kind: str, id: str) -> str | None:
        model = NAMED[kind]

        return self.db.scalar(select(model.name).where(model.id == id))

    def live_tokens(
        self, user_id: str, moment: datetime, organization_id: str | None = None
    ) -> list[ApiToken]:
        query = select(ApiToken).where(
            ApiToken.user_id == user_id,
            ApiToken.revoked_at.is_(None),
            ApiToken.expires_at > moment,
        )

        if organization_id:
            query = query.where(ApiToken.organization_id == organization_id)

        return list(self.db.scalars(query))

    def clients_of(self, token_ids: list[str]) -> list[ApiTokenClient]:
        return list(
            self.db.scalars(
                select(ApiTokenClient).where(ApiTokenClient.token_id.in_(token_ids))
            )
        )

    def revoke_tokens(self, user_id: str, moment: datetime) -> int:
        return affected(
            self.db,
            update(ApiToken)
            .where(
                ApiToken.user_id == user_id,
                ApiToken.revoked_at.is_(None),
                ApiToken.expires_at > moment,
            )
            .values(revoked_at=moment),
        )

    def forget_verifications(self, identifier: str) -> None:
        self.db.execute(
            delete(Verification).where(Verification.identifier == identifier)
        )

    def verification(self, value: str, prefix: str) -> Verification | None:
        return self.db.scalar(
            select(Verification).where(
                Verification.value == value,
                Verification.identifier.startswith(prefix),
            )
        )

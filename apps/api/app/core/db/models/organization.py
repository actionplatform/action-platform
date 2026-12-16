"""Organizations, their members, invitations, teams, settings and audit events."""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.models.auth import User
from app.core.db.models.base import KEY, SHORT, TEXT_INDEX_PREFIX, Base, now


class Organization(Base):
    __tablename__ = "organization"

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(SHORT, nullable=False, unique=True)
    logo: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    metadata_: Mapped[str | None] = mapped_column("metadata", Text)


class OrganizationSlugAlias(Base):
    __tablename__ = "organization_slug_alias"
    __table_args__ = (Index("ix_organization_slug_alias_org", "organization_id"),)

    slug: Mapped[str] = mapped_column(SHORT, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


class Member(Base):
    __tablename__ = "member"
    __table_args__ = (
        Index("ix_member_user", "user_id"),
        Index("ix_member_org", "organization_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(SHORT, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class Invitation(Base):
    __tablename__ = "invitation"
    __table_args__ = (Index("ix_invitation_org_status", "organization_id", "status"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    email: Mapped[str | None] = mapped_column(SHORT)
    host_kind: Mapped[str | None] = mapped_column(SHORT)
    host_login: Mapped[str | None] = mapped_column(SHORT)
    host_user_id: Mapped[str | None] = mapped_column(SHORT)
    teams: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str | None] = mapped_column(SHORT)
    status: Mapped[str] = mapped_column(SHORT, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    inviter_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime)
    email_error: Mapped[str | None] = mapped_column(Text)
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])
    inviter: Mapped[User] = relationship(foreign_keys=[inviter_id])


class Team(Base):
    __tablename__ = "team"
    __table_args__ = (
        Index(
            "ix_team_org_name",
            "organization_id",
            "name",
            mysql_length={"name": TEXT_INDEX_PREFIX},
        ),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(SHORT, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    oncall: Mapped[str | None] = mapped_column(Text)
    support_name: Mapped[str | None] = mapped_column(Text)
    support_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])


class TeamMember(Base):
    __tablename__ = "team_member"
    __table_args__ = (
        Index("ix_team_member_user", "user_id"),
        Index("ix_team_member_team_user", "team_id", "user_id"),
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    team_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("team.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(SHORT, nullable=False, default="developer")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    team: Mapped[Team] = relationship(foreign_keys=[team_id])
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class OrganizationSetting(Base):
    __tablename__ = "organization_setting"

    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), primary_key=True
    )
    git_author_name: Mapped[str] = mapped_column(Text, nullable=False)
    git_author_email: Mapped[str] = mapped_column(Text, nullable=False)
    change_flow: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="manual", server_default="manual"
    )
    back_merge: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="auto", server_default="auto"
    )
    timezone: Mapped[str] = mapped_column(
        SHORT, nullable=False, default="UTC", server_default="UTC"
    )
    live_retention_days: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    organization: Mapped[Organization] = relationship(foreign_keys=[organization_id])


class ApiToken(Base):
    __tablename__ = "api_token"
    __table_args__ = (Index("ix_api_token_user", "user_id"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[str | None] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(SHORT, nullable=False)
    project_id: Mapped[str | None] = mapped_column(KEY)
    app_id: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    organization: Mapped[Organization | None] = relationship(
        foreign_keys=[organization_id]
    )


class ApiTokenClient(Base):
    __tablename__ = "api_token_client"
    __table_args__ = (Index("ix_api_token_client_token_name", "token_id", "name"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    token_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("api_token.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(SHORT, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    token: Mapped[ApiToken] = relationship(foreign_keys=[token_id])


class AuditEvent(Base):
    """`invitation.created`, `member.removed`, `team.member_added`… in an organization: who did it, to whom or what, and a JSON payload."""

    __tablename__ = "audit_event"
    __table_args__ = (Index("ix_audit_event_org_at", "organization_id", "at"),)

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    organization_id: Mapped[str] = mapped_column(
        KEY, ForeignKey("organization.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(SHORT, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(KEY)
    actor: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )

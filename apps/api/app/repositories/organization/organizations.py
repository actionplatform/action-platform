"""Organizations, their members and settings."""

from __future__ import annotations

from sqlalchemy import func, select

from action_platform.core.access import ROLES, normalize_role
from app.core.db.models import (
    Member,
    Organization,
    OrganizationSetting,
    OrganizationSlugAlias,
    User,
)
from app.core.shared.clock import now
from app.repositories.base import (
    DEFAULT_GIT_AUTHOR,
    EMAIL,
    DirectoryError,
)
from app.repositories.organization.members import MembersReads
from app.repositories.organization.teams import TeamsWrites

MANUAL = "manual"
CHANGE_FLOWS = (MANUAL, "automatic")
BACK_MERGE_MODES = ("auto", "manual")


class OrganizationsReads(MembersReads):
    def organizations_of(self, user_id: str) -> list[tuple[Organization, str | None]]:
        rows = self.db.execute(
            select(Organization, Member.role)
            .join(Member, Member.organization_id == Organization.id)
            .where(Member.user_id == user_id)
            .order_by(Organization.name)
        ).all()

        return [(organization, normalize_role(role)) for organization, role in rows]

    def organization(self, id_or_slug: str) -> Organization | None:
        found = self.db.scalar(
            select(Organization).where(
                (Organization.id == id_or_slug) | (Organization.slug == id_or_slug)
            )
        )

        if found is not None:
            return found

        return self.db.scalar(
            select(Organization)
            .join(
                OrganizationSlugAlias,
                OrganizationSlugAlias.organization_id == Organization.id,
            )
            .where(OrganizationSlugAlias.slug == id_or_slug)
        )

    def slug_owner(self, slug: str) -> str | None:
        return self.db.scalar(
            select(Organization.id).where(Organization.slug == slug)
        ) or self.db.scalar(
            select(OrganizationSlugAlias.organization_id).where(
                OrganizationSlugAlias.slug == slug
            )
        )

    def slug_aliases(self, organization_ids: list[str]) -> dict[str, str]:
        if not organization_ids:
            return {}

        return {
            slug: organization_id
            for slug, organization_id in self.db.execute(
                select(
                    OrganizationSlugAlias.slug, OrganizationSlugAlias.organization_id
                ).where(OrganizationSlugAlias.organization_id.in_(organization_ids))
            )
        }

    def members_of(self, organization_id: str) -> list[tuple[Member, User]]:
        rows = self.db.execute(
            select(Member, User)
            .join(User, User.id == Member.user_id)
            .where(Member.organization_id == organization_id)
            .order_by(Member.created_at)
        ).all()

        return [(member, user) for member, user in rows]

    def set_member_role(self, organization_id: str, user_id: str, role: str) -> None:
        if role not in ROLES:
            raise DirectoryError(f"role must be one of {', '.join(ROLES)}")

        member = self.db.scalar(
            select(Member).where(
                Member.organization_id == organization_id, Member.user_id == user_id
            )
        )

        if member is None:
            raise DirectoryError("member not found")

        owners = (
            self.db.scalar(
                select(func.count())
                .select_from(Member)
                .where(
                    Member.organization_id == organization_id, Member.role == "owner"
                )
            )
            or 0
        )

        if member.role == "owner" and role != "owner" and owners <= 1:
            raise DirectoryError("the organization needs at least one owner")

        member.role = role
        self.db.flush()

    def git_author_of(self, organization_id: str) -> tuple[str, str]:
        row = self.db.get(OrganizationSetting, organization_id)

        return (
            (row.git_author_name, row.git_author_email) if row else DEFAULT_GIT_AUTHOR
        )

    def change_flow_of(self, organization_id: str) -> str:
        row = self.db.get(OrganizationSetting, organization_id)

        return row.change_flow if row and row.change_flow in CHANGE_FLOWS else MANUAL

    def back_merge_of(self, organization_id: str) -> str:
        row = self.db.get(OrganizationSetting, organization_id)

        return row.back_merge if row and row.back_merge in BACK_MERGE_MODES else "auto"

    def timezone_of(self, organization_id: str) -> str:
        row = self.db.get(OrganizationSetting, organization_id)

        return row.timezone if row and row.timezone else "UTC"


class OrganizationsWrites(OrganizationsReads, TeamsWrites):
    def remove_member(self, organization_id: str, user_id: str) -> None:
        member = self.db.scalar(
            select(Member).where(
                Member.organization_id == organization_id, Member.user_id == user_id
            )
        )

        if member is None:
            raise DirectoryError("member not found")

        owners = (
            self.db.scalar(
                select(func.count())
                .select_from(Member)
                .where(
                    Member.organization_id == organization_id, Member.role == "owner"
                )
            )
            or 0
        )

        if member.role == "owner" and owners <= 1:
            raise DirectoryError("the organization needs at least one owner")

        for team in self.teams_of(organization_id):
            self.remove_team_member(organization_id, team.id, user_id)

        self.db.delete(member)
        self.db.flush()

    def rename_organization(self, organization_id: str, name: str) -> Organization:
        organization = self.db.get(Organization, organization_id)

        if organization is None:
            raise DirectoryError("organization not found")

        organization.name = name
        self.db.flush()

        return organization

    def change_slug(self, organization_id: str, slug: str) -> Organization:
        organization = self.db.get(Organization, organization_id)

        if organization is None:
            raise DirectoryError("organization not found")

        if organization.slug == slug:
            return organization

        previous = organization.slug
        reclaimed = self.db.get(OrganizationSlugAlias, slug)

        if reclaimed is not None:
            self.db.delete(reclaimed)

        organization.slug = slug
        self.db.flush()
        self.db.add(
            OrganizationSlugAlias(
                slug=previous, organization_id=organization_id, created_at=now()
            )
        )
        self.db.flush()

        return organization

    def set_git_author(
        self, organization_id: str, name: str, email: str
    ) -> tuple[str, str]:
        name = name.strip()
        email = email.strip().lower()

        if not name:
            raise DirectoryError("name is required")

        if not EMAIL.match(email):
            raise DirectoryError("enter a valid email")

        row = self.db.get(OrganizationSetting, organization_id)

        if row is None:
            row = OrganizationSetting(
                organization_id=organization_id,
                git_author_name=name,
                git_author_email=email,
            )
            self.db.add(row)
        else:
            row.git_author_name = name
            row.git_author_email = email

        row.updated_at = now()
        self.db.flush()

        return name, email

    def set_change_flow(self, organization_id: str, mode: str) -> str:
        if mode not in CHANGE_FLOWS:
            raise DirectoryError("the mode is automatic or manual")

        row = self.db.get(OrganizationSetting, organization_id)

        if row is None:
            row = OrganizationSetting(
                organization_id=organization_id,
                git_author_name=DEFAULT_GIT_AUTHOR[0],
                git_author_email=DEFAULT_GIT_AUTHOR[1],
            )
            self.db.add(row)

        row.change_flow = mode
        row.updated_at = now()
        self.db.flush()

        return mode

    def set_back_merge(self, organization_id: str, mode: str) -> str:
        if mode not in BACK_MERGE_MODES:
            raise DirectoryError("back-merge mode is auto or manual")

        row = self.db.get(OrganizationSetting, organization_id)

        if row is None:
            name, email = DEFAULT_GIT_AUTHOR
            row = OrganizationSetting(
                organization_id=organization_id,
                git_author_name=name,
                git_author_email=email,
                back_merge=mode,
            )
            self.db.add(row)
        else:
            row.back_merge = mode

        row.updated_at = now()
        self.db.flush()

        return mode

    def set_timezone(self, organization_id: str, zone: str) -> str:
        """`zone` is an IANA name the caller already checked."""
        row = self.db.get(OrganizationSetting, organization_id)

        if row is None:
            name, email = DEFAULT_GIT_AUTHOR
            row = OrganizationSetting(
                organization_id=organization_id,
                git_author_name=name,
                git_author_email=email,
                timezone=zone,
            )
            self.db.add(row)
        else:
            row.timezone = zone

        row.updated_at = now()
        self.db.flush()

        return zone

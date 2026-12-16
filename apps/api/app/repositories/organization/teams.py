"""Teams and who is in them."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy import Select, select

from action_platform.core.access import ADMIN_ROLES, ORG_ROLES, TEAM_ROLES
from app.core.db.models import (
    Member,
    Project,
    Team,
    TeamMember,
    User,
)
from app.core.shared.clock import now
from app.core.shared.ids import new_id, slugify
from app.core.shared.urls import web_url
from app.repositories.base import (
    DirectoryError,
)
from app.repositories.organization.members import MembersReads

CONTACT_LIMITS = {"oncall": 200, "support_name": 100}


class TeamsReads(MembersReads):
    def team(self, organization_id: str, team_id: str) -> Team | None:
        return self.db.scalar(
            select(Team).where(
                Team.id == team_id, Team.organization_id == organization_id
            )
        )

    @staticmethod
    def teams_listing(organization_id: str) -> Select[Team]:
        return (
            select(Team)
            .where(Team.organization_id == organization_id)
            .order_by(Team.name)
        )

    def teams_of(self, organization_id: str) -> list[Team]:
        return list(self.db.scalars(self.teams_listing(organization_id)))

    def teams_in(self, organization_ids: list[str]) -> dict[str, Team]:
        """team id → team, for every team of the organizations."""
        if not organization_ids:
            return {}

        return {
            team.id: team
            for team in self.db.scalars(
                select(Team).where(Team.organization_id.in_(organization_ids))
            )
        }

    def users_by_email(self, emails: list[str]) -> dict[str, User]:
        """email (lowercase) → user, for the emails that have an account."""
        if not emails:
            return {}

        return {
            u.email.lower(): u
            for u in self.db.scalars(select(User).where(User.email.in_(emails)))
        }

    def users_by_id(self, user_ids: set[str]) -> dict[str, User]:
        if not user_ids:
            return {}

        return {
            user.id: user
            for user in self.db.scalars(select(User).where(User.id.in_(user_ids)))
        }

    def team_members_of(self, team_id: str) -> list[User]:
        return [user for user, _ in self.team_roster(team_id)]

    def team_roster(self, team_id: str) -> list[tuple[User, str]]:
        """Each member of the team with their role in it."""
        rows = self.db.execute(
            select(User, TeamMember.role)
            .join(TeamMember, TeamMember.user_id == User.id)
            .where(TeamMember.team_id == team_id)
            .order_by(User.name)
        ).all()

        return [(user, role) for user, role in rows]

    def rosters_of(self, team_ids: list[str]) -> dict[str, list[tuple[User, str]]]:
        """team id → each member with their role in it, by name; one query for every team."""
        found: dict[str, list[tuple[User, str]]] = {}

        if not team_ids:
            return found

        for team_id, user, role in self.db.execute(
            select(TeamMember.team_id, User, TeamMember.role)
            .join(User, User.id == TeamMember.user_id)
            .where(TeamMember.team_id.in_(team_ids))
            .order_by(User.name)
        ):
            found.setdefault(team_id, []).append((user, role))

        return found

    def projects_by_team(self, team_ids: list[str]) -> dict[str, list[Project]]:
        """team id → the projects it owns, by name; one query for every team."""
        found: dict[str, list[Project]] = {}

        if not team_ids:
            return found

        for project in self.db.scalars(
            select(Project).where(Project.team_id.in_(team_ids)).order_by(Project.name)
        ):
            found.setdefault(project.team_id or "", []).append(project)

        return found

    def team_projects_of(self, team_id: str) -> list[Project]:
        return list(
            self.db.scalars(
                select(Project).where(Project.team_id == team_id).order_by(Project.name)
            )
        )

    def team_role(self, team_id: str, user_id: str) -> str | None:
        return self.db.scalar(
            select(TeamMember.role).where(
                TeamMember.team_id == team_id, TeamMember.user_id == user_id
            )
        )

    def seats_of(self, organization_id: str) -> dict[str, list[tuple[Team, str]]]:
        """user id → each team of the organization they are in, with their role there."""
        seats: dict[str, list[tuple[Team, str]]] = {}

        for team, user_id, role in self.db.execute(
            select(Team, TeamMember.user_id, TeamMember.role)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .where(Team.organization_id == organization_id)
            .order_by(Team.name)
        ).all():
            seats.setdefault(user_id, []).append((team, role))

        return seats

    def memberships_of(self, user_id: str) -> list[tuple[str, str, str]]:
        """(organization id, team id, role) for every team the user is in."""
        return [
            (org_id, team_id, role)
            for org_id, team_id, role in self.db.execute(
                select(Team.organization_id, TeamMember.team_id, TeamMember.role)
                .join(Team, Team.id == TeamMember.team_id)
                .where(TeamMember.user_id == user_id)
            ).all()
            if role in TEAM_ROLES
        ]

    def create_team(
        self, organization_id: str, name: str, description: str = ""
    ) -> Team:
        name = name.strip()

        if not name:
            raise DirectoryError("name is required")

        slug = slugify(name)

        if self.db.scalar(
            select(Team.id).where(
                Team.organization_id == organization_id, Team.slug == slug
            )
        ):
            raise DirectoryError(f"a team named {name} already exists")

        team = Team(
            id=new_id(),
            organization_id=organization_id,
            name=name,
            slug=slug,
            description=description.strip() or None,
            created_at=now(),
        )
        self.db.add(team)
        self.db.flush()

        return team

    def general_team(self, organization_id: str) -> Team:
        """The organization's General team, created when it has none."""
        found = self.db.scalar(
            select(Team).where(
                Team.organization_id == organization_id, Team.slug == "general"
            )
        )

        return found or self.create_team(organization_id, "General")

    def add_team_member(
        self, organization_id: str, team_id: str, user_id: str, role: str
    ) -> None:
        """Put the user in the team with `role`; one already in it takes the new role."""
        if role not in TEAM_ROLES:
            raise DirectoryError(f"team role must be one of {', '.join(TEAM_ROLES)}")

        if self.team(organization_id, team_id) is None:
            raise DirectoryError("team not found")

        if self.role_in(user_id, organization_id) is None:
            raise DirectoryError("not a member of the organization")

        row = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id, TeamMember.user_id == user_id
            )
        )

        if row is not None:
            row.role = role
        else:
            self.db.add(
                TeamMember(
                    id=new_id(),
                    team_id=team_id,
                    user_id=user_id,
                    role=role,
                    created_at=now(),
                )
            )

        self.db.flush()

    def seat_member(
        self,
        organization_id: str,
        user_id: str,
        role: str,
        teams: dict[str, str] | None = None,
    ) -> str:
        """Make the user a member: `role` is an organization role (owner, admin, member) or, for a member, a team role; a member who names no team joins General with that role, or developer. Returns the organization role given."""
        if role not in ORG_ROLES and role not in TEAM_ROLES:
            raise DirectoryError(
                f"role must be one of {', '.join(ORG_ROLES + TEAM_ROLES)}"
            )

        org_role = role if role in ORG_ROLES else "member"
        self.db.add(
            Member(
                id=new_id(),
                organization_id=organization_id,
                user_id=user_id,
                role=org_role,
                created_at=now(),
            )
        )
        self.db.flush()

        if org_role in ADMIN_ROLES:
            return org_role

        seats = teams or {
            self.general_team(organization_id).id: (
                role if role in TEAM_ROLES else "developer"
            )
        }

        for team_id, team_role in seats.items():
            self.add_team_member(organization_id, team_id, user_id, team_role)

        return org_role

    def set_team_role(
        self, organization_id: str, team_id: str, user_id: str, role: str
    ) -> None:
        if role not in TEAM_ROLES:
            raise DirectoryError(f"team role must be one of {', '.join(TEAM_ROLES)}")

        if self.team(organization_id, team_id) is None:
            raise DirectoryError("team not found")

        row = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id, TeamMember.user_id == user_id
            )
        )

        if row is None:
            raise DirectoryError("not a member of the team")

        row.role = role
        self.db.flush()


class TeamsWrites(TeamsReads):
    def update_team(
        self,
        organization_id: str,
        team_id: str,
        name: str,
        description: str,
        contacts: Mapping[str, str | None] | None = None,
    ) -> Team:
        team = self.team(organization_id, team_id)

        if team is None:
            raise DirectoryError("team not found")

        name = name.strip()

        if not name:
            raise DirectoryError("name is required")

        cleaned = self._contacts(contacts or {})
        team.name = name
        team.slug = slugify(name)
        team.description = description.strip() or None

        for field, value in cleaned.items():
            setattr(team, field, value)

        self.db.flush()

        return team

    @staticmethod
    def _contacts(sent: Mapping[str, str | None]) -> dict[str, str | None]:
        """The contact fields trimmed; empty clears one, a support URL must be http(s)."""
        cleaned: dict[str, str | None] = {}

        for field, value in sent.items():
            if field == "support_url":
                try:
                    cleaned[field] = web_url(value, "support url")
                except ValueError as e:
                    raise DirectoryError(str(e)) from None

                continue

            text = (value or "").strip()
            limit = CONTACT_LIMITS[field]

            if len(text) > limit:
                raise DirectoryError(
                    f"{field.replace('_', ' ')} must be at most {limit} characters"
                )

            cleaned[field] = text or None

        return cleaned

    def delete_team(self, organization_id: str, team_id: str) -> None:
        team = self.team(organization_id, team_id)

        if team is None:
            raise DirectoryError("team not found")

        self.db.delete(team)
        self.db.flush()

    def remove_team_member(
        self, organization_id: str, team_id: str, user_id: str
    ) -> None:
        if self.team(organization_id, team_id) is None:
            raise DirectoryError("team not found")

        row = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id, TeamMember.user_id == user_id
            )
        )

        if row is not None:
            self.db.delete(row)
            self.db.flush()

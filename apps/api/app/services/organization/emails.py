"""Whose e-mail address a caller sees in the people listings: everyone's with `org.manage` (owner, admin), their own, and those of the members of a team they maintain."""

from action_platform.core.access import can
from app.core.db.models import Team, User
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller


class EmailReach:
    def __init__(self, everyone: bool, user_id: str, people: frozenset[str]) -> None:
        self.everyone = everyone
        self.user_id = user_id
        self.people = people

    @classmethod
    def of(
        cls,
        caller: Caller,
        org: OrganizationRef,
        seats: dict[str, list[tuple[Team, str]]],
    ) -> "EmailReach":
        """From `seats` (user id → each team they are in, with their role there) of the organization."""
        maintained = {
            team_id
            for team_id, role in caller.team_roles_in(org.id).items()
            if can(role, "team.manage")
        }
        people = frozenset(
            user_id
            for user_id, teams in seats.items()
            if any(team.id in maintained for team, _ in teams)
        )

        return cls(can(caller.role_in(org.id), "org.manage"), caller.user.id, people)

    def sees(self, user_id: str) -> bool:
        return self.everyone or user_id == self.user_id or user_id in self.people

    def email(self, user: User) -> str | None:
        return user.email if self.sees(user.id) else None

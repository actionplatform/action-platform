"""The organization's people on one session: members, teams and invitations, with the rules an invitation follows."""

from collections.abc import Sequence
from typing import Protocol
from zoneinfo import available_timezones

from action_platform.core.access import ADMIN_ROLES, ORG_ROLES, TEAM_ROLES
from app.core.db.models import Invitation, User
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared import people
from app.repositories.organization import OrganizationRepository
from app.repositories.organization.invitations import invitation_teams
from app.schemas.organization import InvitationRow, TeamRole
from app.services.organization.invitation_email import email_state


class TeamSeat(Protocol):
    team_id: str
    role: str


class OrganizationDirectory(OrganizationRepository):
    def invitation_seats(
        self,
        organization_id: str,
        role: str,
        team_ids: Sequence[str],
        seats: Sequence[TeamSeat],
    ) -> tuple[str, dict[str, str] | None]:
        """The organization role and the teams an invitation names. `role` is owner, admin or member, and a member picks at least one team with a role in each; a team role as `role` (older clients) stands for a member with that role in `team_ids`, or in General."""
        if role in TEAM_ROLES:
            teams = dict.fromkeys(team_ids, role) or {
                self.general_team(organization_id).id: role
            }
            role = "member"
        else:
            teams = {seat.team_id: seat.role for seat in seats} or dict.fromkeys(
                team_ids, "developer"
            )

        for team_id in teams:
            if self.team(organization_id, team_id) is None:
                raise NotFound(f"team {team_id} not found")

        if role in ADMIN_ROLES:
            return role, teams or None

        if role != "member":
            raise Invalid(f"role must be one of {', '.join(ORG_ROLES)}")

        if not teams:
            raise Invalid("a member joins at least one team: pick a team and a role")

        return role, teams

    def invitation_row(
        self, invitation: Invitation, inviter: User, emailing: bool
    ) -> InvitationRow:
        names = {t.id: t.name for t in self.teams_of(invitation.organization_id)}
        seats = invitation_teams(invitation)

        return InvitationRow(
            id=invitation.id,
            email=invitation.email,
            login=invitation.host_login,
            host_kind=invitation.host_kind,
            teams=[names[t] for t in seats if t in names],
            team_roles=[
                TeamRole.of(t, names[t], r) for t, r in seats.items() if t in names
            ],
            role=invitation.role,
            status=invitation.status,
            expires_at=invitation.expires_at,
            created_at=invitation.created_at,
            inviter=people.label(inviter) or "",
            emailed_at=invitation.emailed_at,
            email_error=invitation.email_error,
            email_state=email_state(invitation, emailing),
        )

    def cancel_invitation(self, organization_id: str, id: str) -> None:
        """Only a pending invitation is canceled; one already used, or canceled, stays as it is."""
        found = self.invitation(id)

        if (
            found is not None
            and found[0].organization_id == organization_id
            and found[0].status != "pending"
        ):
            raise Conflict(
                f"this invitation is {found[0].status}: only a pending one can be canceled"
            )

        super().cancel_invitation(organization_id, id)

    def leave(self, organization_id: str, user_id: str) -> None:
        """Take `user_id` out of the organization and every team of it at their own request; the last owner stays."""
        role = self.role_in(user_id, organization_id)

        if role is None:
            raise NotFound("organization not found")

        if role == "owner" and self.owner_count(organization_id) <= 1:
            raise Conflict(
                "the organization needs at least one owner: make someone else an owner before leaving"
            )

        self.remove_member(organization_id, user_id)

    def change_timezone(self, organization_id: str, zone: str) -> str:
        """The zone freezes and the calendar are read in: an IANA name such as `America/Sao_Paulo`, or `UTC`."""
        zone = zone.strip()

        if zone != "UTC" and zone not in available_timezones():
            raise Invalid(f"{zone or 'an empty name'} is not a known time zone")

        return self.set_timezone(organization_id, zone)


__all__ = ["OrganizationDirectory"]

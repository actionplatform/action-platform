"""The organization's people on one session: members, teams and invitations, with the rules an invitation follows and the audit events their changes leave."""

from collections.abc import Mapping, Sequence
from typing import Any, Protocol
from zoneinfo import available_timezones

from action_platform.core.access import ADMIN_ROLES, ORG_ROLES, TEAM_ROLES
from app.core.db.models import Invitation, Organization, Team, User
from app.core.errors import Conflict, Invalid, NotFound
from app.core.shared import people
from app.repositories.organization import OrganizationRepository
from app.repositories.organization.invitations import invitation_teams
from app.schemas.organization import InvitationRow, TeamRole
from app.services.organization.audit import AuditKind, AuditTrail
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

    @property
    def audit(self) -> AuditTrail:
        return AuditTrail(self.db)

    def invite(
        self,
        organization_id: str,
        actor_id: str,
        email: str,
        role: str,
        teams: dict[str, str] | None,
    ) -> Invitation:
        invitation = self.create_invitation(
            organization_id, actor_id, email, role, teams
        )
        self.invited(invitation, actor_id)

        return invitation

    def invited(self, invitation: Invitation, actor_id: str, **context: Any) -> None:
        """Record that `actor_id` issued `invitation`."""
        self.audit.record(
            invitation.organization_id,
            AuditKind.INVITATION_CREATED,
            actor_id,
            invitee(invitation),
            role=invitation.role,
            teams=self._seats_named(invitation),
            **context,
        )

    def joined(
        self, organization_id: str, user: User, actor_id: str, **context: Any
    ) -> None:
        """Record that `actor_id` made `user` a member without an invitation, with the organization role and team seats they hold now."""
        self.audit.record(
            organization_id,
            AuditKind.MEMBER_ADDED,
            actor_id,
            people.label(user) or user.id,
            member_id=user.id,
            email=user.email,
            role=self.role_in(user.id, organization_id),
            teams=self._seats_of(organization_id, user.id),
            **context,
        )

    def change_member_role(
        self, organization_id: str, user_id: str, role: str, actor_id: str
    ) -> None:
        before = self.role_in(user_id, organization_id)
        self.set_member_role(organization_id, user_id, role)

        if before == role:
            return

        user = self.users_by_id({user_id}).get(user_id)
        self.audit.record(
            organization_id,
            AuditKind.MEMBER_ROLE_CHANGED,
            actor_id,
            people.label(user) or user_id,
            member_id=user_id,
            email=user.email if user else None,
            before=before,
            after=role,
        )

    def accept(
        self,
        id: str,
        user: User,
        verified_login: str | None = None,
        verified_subject: str | None = None,
    ) -> Organization:
        organization = self.accept_invitation(
            id, user, verified_login=verified_login, verified_subject=verified_subject
        )
        found = self.invitation(id)

        if found is not None:
            self.audit.record(
                organization.id,
                AuditKind.INVITATION_ACCEPTED,
                user.id,
                invitee(found[0]),
                role=found[0].role,
                teams=self._seats_named(found[0]),
            )

        return organization

    def cancel_invitation(
        self, organization_id: str, id: str, actor_id: str | None = None
    ) -> None:
        """Only a pending invitation is canceled; one already used, or canceled, stays as it is."""
        found = self.invitation(id)
        mine = found is not None and found[0].organization_id == organization_id

        if found is not None and mine and found[0].status != "pending":
            raise Conflict(
                f"this invitation is {found[0].status}: only a pending one can be canceled"
            )

        super().cancel_invitation(organization_id, id)

        if found is not None and mine:
            self.audit.record(
                organization_id,
                AuditKind.INVITATION_CANCELLED,
                actor_id,
                invitee(found[0]),
                role=found[0].role,
            )

    def remove(self, organization_id: str, user_id: str, actor_id: str) -> None:
        """Take `user_id` out of the organization and its teams, by someone who manages it."""
        role = self.role_in(user_id, organization_id)
        user = self.users_by_id({user_id}).get(user_id)
        self.remove_member(organization_id, user_id)
        self.audit.record(
            organization_id,
            AuditKind.MEMBER_REMOVED,
            actor_id,
            people.label(user) or user_id,
            member_id=user_id,
            email=user.email if user else None,
            role=role,
        )

    def leave(self, organization_id: str, user_id: str) -> None:
        """Take `user_id` out of the organization and every team of it at their own request; the last owner stays."""
        role = self.role_in(user_id, organization_id)

        if role is None:
            raise NotFound("organization not found")

        if role == "owner" and self.owner_count(organization_id) <= 1:
            raise Conflict(
                "the organization needs at least one owner: make someone else an owner before leaving"
            )

        user = self.users_by_id({user_id}).get(user_id)
        self.remove_member(organization_id, user_id)
        self.audit.record(
            organization_id,
            AuditKind.MEMBER_LEFT,
            user_id,
            people.label(user) or user_id,
            member_id=user_id,
            email=user.email if user else None,
            role=role,
        )

    def change_team(
        self,
        organization_id: str,
        team_id: str,
        name: str,
        description: str,
        actor_id: str,
        contacts: Mapping[str, str | None] | None = None,
    ) -> Team:
        before = self.team(organization_id, team_id)
        was = before.name if before is not None else team_id
        team = self.update_team(organization_id, team_id, name, description, contacts)
        self.audit.record(
            organization_id,
            AuditKind.TEAM_UPDATED,
            actor_id,
            team.name,
            team={"id": team.id, "name": team.name},
            before=was,
            after=team.name,
        )

        return team

    def drop_team(self, organization_id: str, team_id: str, actor_id: str) -> None:
        team = self.team(organization_id, team_id)
        name = team.name if team is not None else team_id

        if team is not None:
            owned = [p.name for p in self.team_projects_of(team.id)]

            if owned:
                raise Conflict(
                    f"team {name} still owns projects: {', '.join(owned)}; "
                    "assign them to another team first"
                )

        self.delete_team(organization_id, team_id)
        self.audit.record(
            organization_id,
            AuditKind.TEAM_DELETED,
            actor_id,
            name,
            team={"id": team_id, "name": name},
        )

    def seat_in_team(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        role: str,
        actor_id: str | None,
        approval: str | None = None,
        **context: Any,
    ) -> None:
        """Put `user_id` in the team with `role`, or give them `role` when already in it. `approval` names the approved request that asked for it."""
        before = self.team_role(team_id, user_id)
        self.add_team_member(organization_id, team_id, user_id, role)
        self._team_change(
            organization_id,
            team_id,
            user_id,
            before,
            role,
            actor_id,
            approval,
            **context,
        )

    def change_team_role(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        role: str,
        actor_id: str,
    ) -> None:
        before = self.team_role(team_id, user_id)
        self.set_team_role(organization_id, team_id, user_id, role)
        self._team_change(organization_id, team_id, user_id, before, role, actor_id)

    def unseat_from_team(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        actor_id: str | None,
        approval: str | None = None,
    ) -> None:
        before = self.team_role(team_id, user_id)
        self.remove_team_member(organization_id, team_id, user_id)
        self._team_change(
            organization_id, team_id, user_id, before, None, actor_id, approval
        )

    def _team_change(
        self,
        organization_id: str,
        team_id: str,
        user_id: str,
        before: str | None,
        after: str | None,
        actor_id: str | None,
        approval: str | None = None,
        **context: Any,
    ) -> None:
        if before == after:
            return

        if after is None:
            kind = AuditKind.TEAM_MEMBER_REMOVED
        elif before is None:
            kind = AuditKind.TEAM_MEMBER_ADDED
        else:
            kind = AuditKind.TEAM_MEMBER_ROLE_CHANGED

        team = self.team(organization_id, team_id)
        user = self.users_by_id({user_id}).get(user_id)
        self.audit.record(
            organization_id,
            kind,
            actor_id,
            people.label(user) or user_id,
            member_id=user_id,
            team={"id": team_id, "name": team.name if team else team_id},
            before=before,
            after=after,
            approved=True if approval else None,
            approval=approval,
            **context,
        )

    def _seats_of(self, organization_id: str, user_id: str) -> list[dict[str, Any]]:
        names = {t.id: t.name for t in self.teams_of(organization_id)}

        return [
            {"id": team_id, "name": names[team_id], "role": role}
            for org_id, team_id, role in self.memberships_of(user_id)
            if org_id == organization_id and team_id in names
        ]

    def _seats_named(self, invitation: Invitation) -> list[dict[str, Any]]:
        names = {t.id: t.name for t in self.teams_of(invitation.organization_id)}

        return [
            {"id": team_id, "name": names[team_id], "role": role}
            for team_id, role in invitation_teams(invitation).items()
            if team_id in names
        ]

    def change_timezone(self, organization_id: str, zone: str) -> str:
        """The zone freezes and the calendar are read in: an IANA name such as `America/Sao_Paulo`, or `UTC`."""
        zone = zone.strip()

        if zone != "UTC" and zone not in available_timezones():
            raise Invalid(f"{zone or 'an empty name'} is not a known time zone")

        return self.set_timezone(organization_id, zone)


def invitee(invitation: Invitation) -> str:
    """Who an invitation is for: the e-mail, or the code-host login."""
    if invitation.email:
        return invitation.email

    return f"@{invitation.host_login}" if invitation.host_login else invitation.id


__all__ = ["OrganizationDirectory"]

"""Invitations into an organization."""

from __future__ import annotations

import json

from sqlalchemy import select

from action_platform.core.access import ADMIN_ROLES, ROLES, TEAM_ROLES, can
from app.core.db.models import (
    Invitation,
    Member,
    Organization,
    User,
)
from app.core.shared.clock import now
from app.core.shared.ids import new_id
from app.repositories.base import (
    EMAIL,
    INVITATION_TTL,
    DirectoryBase,
    DirectoryError,
)
from app.repositories.organization.teams import TeamsWrites


class InvitationsReads(DirectoryBase):
    pass


class InvitationsWrites(InvitationsReads, TeamsWrites):
    def invitations_of(self, organization_id: str) -> list[tuple[Invitation, User]]:
        rows = self.db.execute(
            select(Invitation, User)
            .join(User, User.id == Invitation.inviter_id)
            .where(
                Invitation.organization_id == organization_id,
                Invitation.status == "pending",
                Invitation.expires_at > now(),
            )
            .order_by(Invitation.created_at)
        ).all()

        return [(invitation, user) for invitation, user in rows]

    def create_invitation(
        self,
        organization_id: str,
        inviter_id: str,
        email: str,
        role: str,
        teams: dict[str, str] | None = None,
    ) -> Invitation:
        """An invitation by email; one already pending for the address takes the new teams."""
        email = email.strip().lower()
        role, teams = self._seats(organization_id, role, teams)

        if not EMAIL.match(email):
            raise DirectoryError("enter a valid email")

        already = self.db.scalar(
            select(Member.id)
            .join(User, User.id == Member.user_id)
            .where(Member.organization_id == organization_id, User.email == email)
        )

        if already:
            raise DirectoryError("already a member")

        for invitation, _ in self.invitations_of(organization_id):
            if invitation.email == email:
                self.add_invitation_teams(invitation, teams or {})
                invitation.inviter_id = inviter_id

                return invitation

        return self._new_invitation(
            organization_id, inviter_id, role, teams, email=email
        )

    def create_login_invitation(
        self,
        organization_id: str,
        inviter_id: str,
        host_kind: str,
        login: str,
        role: str,
        teams: dict[str, str] | None = None,
        host_user_id: str | None = None,
    ) -> Invitation:
        """An invitation for whoever proves they own `login` on the code host, for people the host shows no email for. `host_user_id` is the account's immutable id: when present it is what must match, the login is only shown."""
        login = login.strip()
        role, teams = self._seats(organization_id, role, teams)

        if not login:
            raise DirectoryError("enter a login")

        for invitation, _ in self.invitations_of(organization_id):
            if (
                invitation.host_kind == host_kind
                and (invitation.host_login or "").lower() == login.lower()
            ):
                self.add_invitation_teams(invitation, teams or {})
                invitation.inviter_id = inviter_id

                self.bind_invitation_host_user(invitation, host_user_id)

                return invitation

        return self._new_invitation(
            organization_id,
            inviter_id,
            role,
            teams,
            host_kind=host_kind,
            host_login=login,
            host_user_id=host_user_id,
        )

    def _seats(
        self, organization_id: str, role: str, teams: dict[str, str] | None
    ) -> tuple[str, dict[str, str] | None]:
        """A team role given as the organization role stands for a member with that role in `teams`, or in General."""
        if role in TEAM_ROLES:
            teams = dict.fromkeys(teams or {}, role) or {
                self.general_team(organization_id).id: role
            }
            role = "member"

        check_invitation(role, teams)

        return role, teams

    def _new_invitation(
        self,
        organization_id: str,
        inviter_id: str,
        role: str,
        teams: dict[str, str] | None,
        email: str | None = None,
        host_kind: str | None = None,
        host_login: str | None = None,
        host_user_id: str | None = None,
    ) -> Invitation:
        moment = now()
        invitation = Invitation(
            id=new_id(),
            organization_id=organization_id,
            email=email,
            host_kind=host_kind,
            host_login=host_login,
            host_user_id=host_user_id,
            teams=json.dumps(dict(sorted(teams.items()))) if teams else None,
            role=role,
            status="pending",
            expires_at=moment + INVITATION_TTL,
            created_at=moment,
            inviter_id=inviter_id,
        )
        self.db.add(invitation)
        self.db.flush()

        return invitation

    def bind_invitation_host_user(
        self, invitation: Invitation, host_user_id: str | None
    ) -> None:
        """Bind a login invitation that has no host account id yet to `host_user_id`; one already bound keeps its id."""
        if not host_user_id or not invitation.host_login or invitation.host_user_id:
            return

        invitation.host_user_id = host_user_id
        self.db.flush()

    def add_invitation_teams(
        self, invitation: Invitation, teams: dict[str, str]
    ) -> None:
        """The teams the person joins on accepting, with their role in each, merged into those already waiting."""
        waiting = invitation_teams(invitation)
        merged = {**waiting, **teams}

        if merged == waiting:
            return

        invitation.teams = json.dumps(dict(sorted(merged.items())))
        self.db.flush()

    def record_invitation_email(self, id: str, error: str | None) -> None:
        invitation = self.db.get(Invitation, id)

        if invitation is None:
            return

        invitation.email_error = error[:1000] if error else None

        if error is None:
            invitation.emailed_at = now()

        self.db.flush()

    def renew_invitation(
        self, organization_id: str, id: str, inviter_id: str
    ) -> Invitation:
        """Same invitation, same link, a fresh expiry, issued again by `inviter_id`."""
        invitation = self.db.scalar(
            select(Invitation).where(
                Invitation.id == id,
                Invitation.organization_id == organization_id,
                Invitation.status == "pending",
            )
        )

        if invitation is None:
            raise DirectoryError("invitation not found")

        invitation.expires_at = now() + INVITATION_TTL
        invitation.inviter_id = inviter_id
        self.db.flush()

        return invitation

    def cancel_invitation(self, organization_id: str, id: str) -> None:
        invitation = self.db.scalar(
            select(Invitation).where(
                Invitation.id == id, Invitation.organization_id == organization_id
            )
        )

        if invitation is not None:
            invitation.status = "canceled"
            self.db.flush()

    def invitation(self, id: str) -> tuple[Invitation, User, Organization] | None:
        row = self.db.execute(
            select(Invitation, User, Organization)
            .join(User, User.id == Invitation.inviter_id)
            .join(Organization, Organization.id == Invitation.organization_id)
            .where(Invitation.id == id)
        ).first()

        return (row[0], row[1], row[2]) if row else None

    def accept_invitation(
        self,
        id: str,
        user: User,
        verified_login: str | None = None,
        verified_subject: str | None = None,
    ) -> Organization:
        """Make `user` a member with the invitation's organization role and put them in its teams with the role named for each. A login invitation needs what the host just proved: the account's immutable id when the invitation holds one, else its login."""
        found = self.invitation(id)

        if found is None:
            raise DirectoryError("invitation not found")

        invitation, inviter, organization = found

        if invitation.status != "pending":
            raise DirectoryError(f"invitation {invitation.status}")

        if invitation.expires_at < now():
            raise DirectoryError("invitation expired")

        self.check_inviter(invitation, inviter, organization)

        if invitation.host_login:
            if not verified_login:
                raise DirectoryError(
                    f"this invitation is for @{invitation.host_login} on "
                    f"{invitation.host_kind}: verify the account to join"
                )

            if invitation.host_user_id:
                matches = verified_subject == invitation.host_user_id
            else:
                matches = (
                    invitation.host_kind != "bitbucket"
                    and invitation.host_login.lower() == verified_login.lower()
                )

            if not matches:
                raise DirectoryError(
                    f"this invitation is for @{invitation.host_login}, "
                    f"not @{verified_login}"
                )
        elif invitation.email != user.email.lower():
            raise DirectoryError(f"this invitation is for {invitation.email}")

        teams = {
            team_id: role
            for team_id, role in invitation_teams(invitation).items()
            if self.team(organization.id, team_id) is not None
        }

        if self.role_in(user.id, organization.id) is None:
            invited = invitation.role or ""
            self.seat_member(
                organization.id,
                user.id,
                invited if invited in ROLES else "member",
                teams,
            )
        else:
            for team_id, role in teams.items():
                self.add_team_member(organization.id, team_id, user.id, role)

        invitation.status = "accepted"
        self.db.flush()

        return organization

    def check_inviter(
        self, invitation: Invitation, inviter: User, organization: Organization
    ) -> None:
        """An invitation holds only while its inviter may still issue it: a member of the organization with org.manage, and an owner for an owner invitation."""
        role = self.role_in(inviter.id, organization.id)
        who = inviter.name or inviter.email

        if role is None:
            raise DirectoryError(
                f"this invitation is no longer valid: {who} is no longer a member "
                f"of {organization.name}; ask an owner or admin for a new one"
            )

        if not inviter_holds(role, invitation.role):
            raise DirectoryError(
                f"this invitation is no longer valid: {who} no longer may invite "
                f"to {organization.name} with this role; ask an owner or admin for a new one"
            )


def inviter_holds(inviter_role: str | None, invited_role: str | None) -> bool:
    """Whether an inviter holding `inviter_role` now may still issue an invitation of `invited_role`: org.manage, and the owner role for an owner invitation."""
    return can(inviter_role, "org.manage") and (
        invited_role != "owner" or inviter_role == "owner"
    )


def check_invitation(role: str, teams: dict[str, str] | None) -> None:
    if role not in ROLES:
        raise DirectoryError(f"role must be one of {', '.join(ROLES)}")

    for team_role in (teams or {}).values():
        if team_role not in TEAM_ROLES:
            raise DirectoryError(f"team role must be one of {', '.join(TEAM_ROLES)}")

    if role not in ADMIN_ROLES and not teams:
        raise DirectoryError("a member joins at least one team: pick a team and a role")


def invitation_teams(invitation: Invitation) -> dict[str, str]:
    """team id → the role the person takes in it on accepting."""
    try:
        teams = json.loads(invitation.teams or "{}")
    except ValueError:
        return {}

    if not isinstance(teams, dict):
        return {}

    return {k: v for k, v in teams.items() if isinstance(k, str) and v in TEAM_ROLES}

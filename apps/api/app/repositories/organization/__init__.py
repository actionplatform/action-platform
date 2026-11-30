"""Organization: organizations and their members, teams, invitations — reads and writes on one session."""

from app.repositories.organization.invitations import InvitationsWrites
from app.repositories.organization.organizations import (
    OrganizationsReads,
    OrganizationsWrites,
)


class OrganizationRepository(OrganizationsWrites, InvitationsWrites):
    pass


__all__ = ["OrganizationRepository", "OrganizationsReads"]

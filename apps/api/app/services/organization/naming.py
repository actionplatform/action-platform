"""What an organization is called: its display name and its slug, which keeps resolving under the slugs it used to have."""

from __future__ import annotations

from typing import Optional

from app.core.db.models import Organization
from app.core.errors import Conflict, Invalid
from app.repositories.organization import OrganizationRepository

RESERVED_SLUGS = frozenset(
    {
        "admin",
        "api",
        "app",
        "auth",
        "dashboard",
        "docs",
        "help",
        "login",
        "logout",
        "new",
        "orgs",
        "organization",
        "organizations",
        "settings",
        "setup",
        "signin",
        "signup",
        "status",
        "support",
        "www",
    }
)


class OrganizationNaming:
    def __init__(self, directory: OrganizationRepository) -> None:
        self.directory = directory

    def apply(
        self, organization: Organization, name: Optional[str], slug: Optional[str]
    ) -> Organization:
        if slug is not None and slug != organization.slug:
            self.check_slug(organization, slug)

        if name is not None:
            organization = self.directory.rename_organization(organization.id, name)

        if slug is not None:
            organization = self.directory.change_slug(organization.id, slug)

        return organization

    def check_slug(self, organization: Organization, slug: str) -> None:
        if slug in RESERVED_SLUGS:
            raise Invalid(f"the slug {slug} is reserved")

        owner = self.directory.slug_owner(slug)

        if owner is not None and owner != organization.id:
            raise Conflict("an organization with this slug already exists")

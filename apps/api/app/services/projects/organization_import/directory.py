"""The one place that legitimately spans organization, projects and integrations on a single session: importing a code-host organization creates all three."""

from app.repositories.projects import ProjectsRepository
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.organization import OrganizationDirectory


class ImportDirectory(OrganizationDirectory, ProjectsRepository, IntegrationsDirectory):
    pass


__all__ = ["ImportDirectory"]

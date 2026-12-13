"""Projects and the apps registered in them (teams are read to say who may reach a project)."""

from app.repositories.projects.archived import (
    ArchivedFilter,
    active_apps,
    archived_app,
    filter_projects,
    listed_apps,
)
from app.repositories.projects.footprint import AppFootprint
from app.repositories.projects.projects import ProjectReach, ProjectsWrites


class ProjectsRepository(ProjectsWrites):
    pass


__all__ = [
    "AppFootprint",
    "ArchivedFilter",
    "ProjectReach",
    "ProjectsRepository",
    "active_apps",
    "archived_app",
    "filter_projects",
    "listed_apps",
]

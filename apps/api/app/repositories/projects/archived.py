"""Which projects and apps are archived: the one condition every reader of active apps joins on."""

from __future__ import annotations

from sqlalchemy import ColumnElement, Select, and_, exists, or_, select

from app.core.db.models import App, Project
from app.schemas.projects import ArchivedFilter


def active_apps() -> ColumnElement[bool]:
    """True for an app whose own row and whose project are not archived; the query joins `Project`."""
    return and_(App.archived_at.is_(None), Project.archived_at.is_(None))


def archived_app(app: App, project: Project | None) -> bool:
    return app.archived_at is not None or (
        project is not None and project.archived_at is not None
    )


def filter_projects(query: Select, archived: ArchivedFilter) -> Select:
    """`exclude` keeps the projects not archived, `only` those archived or holding an archived app, `include` every one."""
    if archived == "exclude":
        return query.where(Project.archived_at.is_(None))

    if archived == "only":
        holds_archived = exists(
            select(App.id).where(
                App.project_id == Project.id, App.archived_at.is_not(None)
            )
        )

        return query.where(or_(Project.archived_at.is_not(None), holds_archived))

    return query


def listed_apps(
    project: Project, apps: list[App], archived: ArchivedFilter
) -> list[App]:
    """The apps of `project` the filter lists: every one of an archived project, else by their own flag."""
    if archived == "include" or project.archived_at is not None:
        return apps

    if archived == "only":
        return [a for a in apps if a.archived_at is not None]

    return [a for a in apps if a.archived_at is None]

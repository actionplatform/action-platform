"""The apps an account reaches, with their project and CI, and how an id or a name finds one."""

from __future__ import annotations

from pydantic import BaseModel

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote
from action_platform.remote.schemas import AppRef, ArchivedFilter, ProjectRow

NO_CI = "-"


class AppListing(BaseModel):
    id: str
    name: str
    project: str
    ci: str | None = None
    archived: bool | None = None


def archived_query(archived: ArchivedFilter) -> dict[str, ArchivedFilter]:
    """The `archived` argument of a projects listing; none for the default, which leaves archived ones out."""
    return {} if archived == "exclude" else {"archived": archived}


def candidates(
    remote: Remote,
    organization: str | None = None,
    ci: bool = False,
    archived: ArchivedFilter = "exclude",
) -> list[tuple[ProjectRow, AppRef]]:
    """Every (project, app) pair the token reaches; with `ci`, each app carries its CI kind."""
    wanted = archived_query(archived)
    projects = (
        remote.projects(organization=organization, ci=True, **wanted)
        if ci
        else remote.projects(organization=organization, **wanted)
    )

    return [(project, app) for project in projects for app in project.apps]


def find_app(
    remote: Remote,
    wanted: str,
    names: bool = False,
    shows: str = "apps_list",
    archived: ArchivedFilter = "exclude",
) -> tuple[ProjectRow, AppRef]:
    """The app whose id is `wanted`, or with `names` the one named `wanted`; an ambiguous name lists its candidates."""
    pairs = candidates(remote, archived=archived)

    for project, app in pairs:
        if wanted in (app.registry_id, app.id):
            return project, app

    named = [(project, app) for project, app in pairs if names and app.name == wanted]

    if len(named) == 1:
        return named[0]

    if named:
        options = ", ".join(
            f"{app.registry_id} ({project.name})" for project, app in named
        )

        raise ActionPlatformError(
            f"{len(named)} apps are named {wanted!r}: pass one id: {options}"
        )

    raise ActionPlatformError(f"no app {wanted!r}: {shows} shows them")


def ci_kind(app: AppRef) -> str:
    """The kind of CI the listing returned for the app, or `-` when it has none."""
    return app.ci if app.ci and app.ci != "none" else NO_CI


def listing(
    remote: Remote,
    organization: str | None = None,
    with_ci: bool = False,
    archived: ArchivedFilter = "exclude",
) -> list[AppListing]:
    """Id, name and project of each app the token reaches, in one request; `with_ci` adds the CI kind the same request returns."""
    return [
        AppListing(
            id=app.registry_id,
            name=app.name,
            project=project.name,
            ci=ci_kind(app) if with_ci else None,
            archived=True if app.archived_at or project.archived_at else None,
        )
        for project, app in candidates(remote, organization, with_ci, archived)
    ]

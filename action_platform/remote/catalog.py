"""The apps an account reaches, with their project and CI, and how an id or a name finds one."""

from __future__ import annotations

from pydantic import BaseModel

from action_platform.core.exception import ActionPlatformError
from action_platform.remote.client import Remote, RemoteError
from action_platform.remote.schemas import AppRef, ProjectRow

NO_CI = "-"
UNREADABLE = (403, 404)


class AppListing(BaseModel):
    id: str
    name: str
    project: str
    ci: str | None = None


def candidates(
    remote: Remote, organization: str | None = None
) -> list[tuple[ProjectRow, AppRef]]:
    """Every (project, app) pair the token reaches."""
    return [
        (project, app)
        for project in remote.projects(organization=organization)
        for app in project.apps
    ]


def find_app(
    remote: Remote, wanted: str, names: bool = False, shows: str = "apps_list"
) -> tuple[ProjectRow, AppRef]:
    """The app whose id is `wanted`, or with `names` the one named `wanted`; an ambiguous name lists its candidates."""
    pairs = candidates(remote)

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


def ci_of(remote: Remote, project: ProjectRow, app: AppRef) -> str:
    """The kind of CI linked to the app, or `-` when none is or the token may not read it; any other failure is raised."""
    org = project.organization.id if project.organization else None

    try:
        link = remote.app_ci(project.id, app.id, org).link
    except RemoteError as error:
        if error.status in UNREADABLE:
            return NO_CI

        raise

    return link.kind if link.kind != "none" else NO_CI


def listing(
    remote: Remote, organization: str | None = None, with_ci: bool = False
) -> list[AppListing]:
    """Id, name and project of each app the token reaches, in one request; `with_ci` adds the CI kind at one more request per app."""
    return [
        AppListing(
            id=app.registry_id,
            name=app.name,
            project=project.name,
            ci=ci_of(remote, project, app) if with_ci else None,
        )
        for project, app in candidates(remote, organization)
    ]

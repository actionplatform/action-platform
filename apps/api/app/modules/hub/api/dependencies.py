"""The hub services a route declares, and who sees and changes an item: the organization, its project or its app, as the caller reaches them."""

from __future__ import annotations

from typing import Annotated, Any, Protocol, TypeVar

from fastapi import Depends, HTTPException

from app.api.dependencies import allowed, app_of, project_of
from app.api.dependencies.services import get_db
from app.core.errors import ServiceError
from app.modules.hub.services import HubCatalog, HubInstalls, HubPublisher
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory
from app.shared.db import DbSession

READ = "hub.read"
PUBLISH = "hub.publish"
ADMIN = "hub.admin"


class Owned(Protocol):
    scope: str
    project_id: str | None
    app_id: str | None


T = TypeVar("T", bound=Owned)


class HubAccess:
    """Read is `hub.read` at the item's level (viewer and up on its project or app, any member for the organization's); publish and yank are `hub.publish` and `hub.admin` there. An item the caller does not reach does not exist for them."""

    def __init__(
        self, caller: Caller, org: OrganizationRef, writes: ProjectDirectory
    ) -> None:
        self.caller = caller
        self.org = org
        self.writes = writes
        self._projects: dict[str, Any] | None = None

    @property
    def projects(self) -> dict[str, Any]:
        if self._projects is None:
            self._projects = {p.id: p for p in self.writes.projects_of(self.org.id)}

        return self._projects

    def readable(self, item: Owned) -> bool:
        if item.project_id is None:
            return self.caller.allows(self.org.id, READ)[0]

        project = self.projects.get(item.project_id)

        if project is None or not self.caller.reaches(project, item.app_id):
            return False

        return self.caller.may(project, READ)[0]

    def visible(self, item: T) -> T:
        if not self.readable(item):
            raise HTTPException(404, "hub item not found")

        return item

    def allowed(
        self, project_id: str | None, app_id: str | None, permission: str
    ) -> None:
        """`permission` where an item lives: the organization (owner or admin), one project or one app of it."""
        if project_id is None:
            if app_id is not None:
                raise HTTPException(422, "an app item needs its project_id")

            allowed(self.caller, self.org, permission)

            return

        project = project_of(self.writes, self.caller, self.org, project_id, permission)

        if app_id is not None:
            app_of(self.writes, self.caller, project, app_id)

    def holds(self, item: Owned, permission: str) -> bool:
        """Whether the caller holds `permission` where `item` lives, without raising."""
        try:
            self.allowed(item.project_id, item.app_id, permission)
        except (HTTPException, ServiceError):
            return False

        return True

    def permitted(self, item: T, permission: str) -> T:
        """The item, when the caller sees it and holds `permission` where it lives; reading needs nothing more than seeing it."""
        self.visible(item)

        if permission != READ:
            self.allowed(item.project_id, item.app_id, permission)

        return item


def get_catalog(db: DbSession = Depends(get_db)) -> HubCatalog:
    return HubCatalog(db)


def get_publisher(
    db: DbSession = Depends(get_db), catalog: HubCatalog = Depends(get_catalog)
) -> HubPublisher:
    return HubPublisher(db, catalog)


def get_installs(
    db: DbSession = Depends(get_db), catalog: HubCatalog = Depends(get_catalog)
) -> HubInstalls:
    return HubInstalls(db, catalog)


CatalogDep = Annotated[HubCatalog, Depends(get_catalog)]
PublisherDep = Annotated[HubPublisher, Depends(get_publisher)]
InstallsDep = Annotated[HubInstalls, Depends(get_installs)]

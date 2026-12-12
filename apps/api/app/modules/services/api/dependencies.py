"""The services module's service a route declares, and the app a route under `/projects/{project_id}/apps/{app_id}/services` acts on."""

from typing import Annotated, Any

from fastapi import Depends

from app.api.dependencies import app_of, project_of
from app.api.dependencies.services import get_db
from app.modules.services.services import AppServicesService
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory
from app.shared.db import DbSession

BASE = "/projects/{project_id}/apps/{app_id}/services"


def app_at(
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    project_id: str,
    app_id: str,
) -> tuple[Any, Any]:
    """(project, app) when both exist for the caller; 404 otherwise, so a name never leaks."""
    project = project_of(writes, caller, org, project_id)

    return project, app_of(writes, caller, project, app_id)


def get_app_services(db: DbSession = Depends(get_db)) -> AppServicesService:
    return AppServicesService(db)


AppServicesDep = Annotated[AppServicesService, Depends(get_app_services)]

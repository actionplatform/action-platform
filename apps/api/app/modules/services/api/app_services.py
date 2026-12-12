"""An app's services: what it enabled and what the platform offers. Reading takes reaching the app; enabling and disabling take `app.configure` on its project."""

from fastapi import APIRouter, Response

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    permitted,
)
from app.modules.services.api.dependencies import BASE, AppServicesDep, app_at
from app.modules.services.schemas import (
    AppServices,
    AppServiceView,
    ServiceEnable,
    ServiceKindView,
)
from app.modules.services.services import AppServicesService, kind_of

router = APIRouter(prefix="/api/v1", tags=["services"])

CONFIGURE = "app.configure"


def _view(row) -> AppServiceView:
    return AppServiceView(
        kind=row.kind,
        name=kind_of(row.kind).name,
        provider=row.provider,
        enabled_by=row.enabled_by,
        created_at=row.created_at,
    )


def _listing(service: AppServicesService, app_id: str) -> AppServices:
    return AppServices(
        items=[_view(row) for row in service.of_app(app_id)],
        available=[
            ServiceKindView(
                kind=k.kind,
                name=k.name,
                description=k.description,
                providers=list(k.providers),
            )
            for k in service.available()
        ],
    )


@router.get(BASE)
def list_services(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: AppServicesDep,
) -> AppServices:
    """The services the app enabled and every kind it could enable."""
    _, app = app_at(writes, caller, org, project_id, app_id)

    return _listing(service, app.id)


@router.put(BASE + "/{kind}")
def enable_service(
    project_id: str,
    app_id: str,
    kind: str,
    body: ServiceEnable,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: AppServicesDep,
) -> AppServiceView:
    """Enable `kind` on the app; enabling it again answers what is there. platform.toml records it as `<kind> = "platform"` under [services] through apps_service."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, CONFIGURE)

    return _view(service.enable(app.id, kind, body.provider, caller.user.id))


@router.delete(BASE + "/{kind}", status_code=204)
def disable_service(
    project_id: str,
    app_id: str,
    kind: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    service: AppServicesDep,
) -> Response:
    """Disable `kind` on the app; a kind refuses while it still holds something (secrets: while the app has any)."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, CONFIGURE)
    service.disable(app.id, kind)

    return Response(status_code=204)

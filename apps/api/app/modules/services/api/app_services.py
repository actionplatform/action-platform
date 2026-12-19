"""An app's services: what it enabled and what the platform offers. Reading takes reaching the app; enabling and disabling take `app.configure` on its project."""

from collections.abc import Callable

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


def _view(row, summary: dict[str, int] | None = None) -> AppServiceView:
    return AppServiceView(
        kind=row.kind,
        name=kind_of(row.kind).name,
        provider=row.provider,
        enabled_by=row.enabled_by,
        created_at=row.created_at,
        summary=summary or {},
    )


def _listing(
    service: AppServicesService, app_id: str, summarize: Callable[[str], bool]
) -> AppServices:
    return AppServices(
        items=[
            _view(
                row, service.summary(app_id, row.kind) if summarize(row.kind) else None
            )
            for row in service.of_app(app_id)
        ],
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


def _may_view(caller, project, kind: str) -> bool:
    permission = kind_of(kind).view_permission

    return permission is None or caller.may(project, permission)[0]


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
    project, app = app_at(writes, caller, org, project_id, app_id)

    return _listing(
        service,
        app.id,
        lambda kind: _may_view(caller, project, kind),
    )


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

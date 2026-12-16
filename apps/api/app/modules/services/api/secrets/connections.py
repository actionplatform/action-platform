"""Secret connections: the organization's accounts in the secret backend plugins, never tied to a scope. One is the default and every secret is written through it. Every route takes `connect.manage` but the connect template, which the connect command fetches unauthenticated."""

from fastapi import APIRouter, Response
from fastapi.responses import PlainTextResponse

from app.api.dependencies import CallerDep, OrgDep, allowed
from app.modules.services.api.secrets.dependencies import ConnectionsDep, FactoryDep
from app.modules.services.schemas.secrets import (
    BackendView,
    ConnectionChange,
    ConnectionRequest,
    Connections,
    ConnectionTest,
    ConnectionView,
)
from app.modules.services.services.secrets import (
    BackendFactory,
    check_view,
    connection_view,
)

router = APIRouter(prefix="/api/v1/services/secrets", tags=["services"])

MANAGE = "connect.manage"


@router.get("/connections")
def list_connections(
    org: OrgDep, caller: CallerDep, service: ConnectionsDep, factory: FactoryDep
) -> Connections:
    """The organization's connections, the default first, and every secret backend the installed plugins provide."""
    allowed(caller, org, MANAGE)

    return Connections(
        items=[connection_view(row) for row in service.of(org.id)],
        backends=[
            BackendView.model_validate(
                {
                    "slug": slug,
                    "name": name,
                    "package": package,
                    "options": factory.options(slug),
                }
            )
            for slug, name, package in factory.installed()
        ],
    )


@router.get("/backends/{plugin}/connect.yaml", response_class=PlainTextResponse)
def connect_template(plugin: str) -> PlainTextResponse:
    """The connect stack the backend ships, open to anyone: the command the connect button copies fetches it from CloudShell. It holds no secret."""
    return PlainTextResponse(
        BackendFactory.template(plugin), media_type="application/x-yaml"
    )


@router.post("/connections", status_code=201)
def create_connection(
    body: ConnectionRequest, org: OrgDep, caller: CallerDep, service: ConnectionsDep
) -> ConnectionView:
    """A connection to the backend `plugin`; the organization's first, or one sent with `default`, becomes the default."""
    allowed(caller, org, MANAGE)

    return connection_view(service.create(org.id, body, caller.user.id))


@router.patch("/connections/{connection_id}")
def update_connection(
    connection_id: str,
    body: ConnectionChange,
    org: OrgDep,
    caller: CallerDep,
    service: ConnectionsDep,
) -> ConnectionView:
    allowed(caller, org, MANAGE)

    return connection_view(service.update(org.id, connection_id, body))


@router.post("/connections/{connection_id}/default")
def make_default_connection(
    connection_id: str, org: OrgDep, caller: CallerDep, service: ConnectionsDep
) -> ConnectionView:
    """Make the connection the default: the next write of every secret goes there."""
    allowed(caller, org, MANAGE)

    return connection_view(service.make_default(org.id, connection_id))


@router.post("/connections/{connection_id}/test")
def test_connection(
    connection_id: str, org: OrgDep, caller: CallerDep, service: ConnectionsDep
) -> ConnectionTest:
    """Ask the backend whether the connection works, step by step; its answer is kept as the connection's state."""
    allowed(caller, org, MANAGE)

    return check_view(*service.test(org.id, connection_id))


@router.delete("/connections/{connection_id}", status_code=204)
def delete_connection(
    connection_id: str, org: OrgDep, caller: CallerDep, service: ConnectionsDep
) -> Response:
    """Refused while a secret keeps its value there, and for the default while another connection exists."""
    allowed(caller, org, MANAGE)
    service.delete(org.id, connection_id)

    return Response(status_code=204)

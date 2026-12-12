"""An app's secrets: name, scopes, version and per-scope state. A value is sent, never returned. Reading takes reaching the app; writing, retrying and deleting take `secrets.manage` on its project and the secrets service enabled on the app."""

from typing import Any

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import (
    CallerDep,
    OrgDep,
    ProjectDirectoryDep,
    permitted,
)
from app.modules.services import AppServicesService
from app.modules.services.api import BASE, AppServicesDep, app_at
from app.modules.services.api.secrets.dependencies import CatalogDep
from app.modules.services.schemas.secrets import (
    AccessLog,
    SecretRequest,
    SecretRetry,
    Secrets,
    SecretView,
    SecretWrite,
)
from app.modules.services.services.secrets import KIND, log_view, secret_view
from app.schemas.refs import OrganizationRef
from app.services.access.caller import Caller
from app.services.projects.directory import ProjectDirectory

router = APIRouter(prefix="/api/v1", tags=["services"])

SECRETS = BASE + "/secrets"
ONE = SECRETS + "/{secret_id}"
MANAGE = "secrets.manage"


def _writable(
    writes: ProjectDirectory,
    caller: Caller,
    org: OrganizationRef,
    services: AppServicesService,
    project_id: str,
    app_id: str,
) -> Any:
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, MANAGE)
    services.require(app.id, KIND)

    return app


@router.get(SECRETS)
def list_secrets(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
) -> Secrets:
    """The app's secrets, each with its scopes and their state (`pending`, `applied`, `failed`); never a value."""
    _, app = app_at(writes, caller, org, project_id, app_id)

    return Secrets(
        items=[secret_view(row, scopes) for row, scopes in catalog.of_app(app.id)]
    )


@router.post(SECRETS, status_code=201)
def create_secret(
    project_id: str,
    app_id: str,
    body: SecretRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    services: AppServicesDep,
    catalog: CatalogDep,
) -> SecretView:
    """Register a secret on one or several scopes and write its value through the organization's default connection, one scope at a time: a scope the backend refused is `failed` and can be retried."""
    app = _writable(writes, caller, org, services, project_id, app_id)

    return secret_view(*catalog.create(org.id, app.id, body, caller.user.id))


@router.get(SECRETS + "/access-log")
def secrets_access_log(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    limit: int = Query(100, ge=1, le=500),
) -> AccessLog:
    """Every write to the app's secrets, newest first: who, which secret and scope, what and how it ended."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, MANAGE)

    return AccessLog(items=[log_view(row) for row in catalog.log(app.id, limit)])


@router.get(ONE)
def get_secret(
    project_id: str,
    secret_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
) -> SecretView:
    _, app = app_at(writes, caller, org, project_id, app_id)

    return secret_view(*catalog.get(app.id, secret_id))


@router.put(ONE)
def overwrite_secret(
    project_id: str,
    app_id: str,
    secret_id: str,
    body: SecretWrite,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    services: AppServicesDep,
    catalog: CatalogDep,
) -> SecretView:
    """Overwrite the value as a new version everywhere the secret is applied; `scopes` replaces where, and a scope left out loses its value."""
    app = _writable(writes, caller, org, services, project_id, app_id)

    return secret_view(*catalog.overwrite(app.id, secret_id, body, caller.user.id))


@router.post(ONE + "/scopes/{scope}/retry")
def retry_secret_scope(
    project_id: str,
    app_id: str,
    secret_id: str,
    scope: str,
    body: SecretRetry,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    services: AppServicesDep,
    catalog: CatalogDep,
) -> SecretView:
    """Write a `pending` or `failed` scope again: with `value`, that value; without, the current version copied from a scope where it was applied."""
    app = _writable(writes, caller, org, services, project_id, app_id)
    value = body.value.get_secret_value() if body.value is not None else None

    return secret_view(*catalog.retry(app.id, secret_id, scope, value, caller.user.id))


@router.delete(
    ONE,
    status_code=204,
    responses={409: {"model": SecretView, "description": "Scopes still held"}},
)
def delete_secret(
    project_id: str,
    app_id: str,
    secret_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    services: AppServicesDep,
    catalog: CatalogDep,
) -> Response:
    """Remove the value from every scope, then the secret (`204`). A scope the backend refuses stays `failed` and keeps the secret: `409` answers the secret with those scopes, and deleting again retries them."""
    app = _writable(writes, caller, org, services, project_id, app_id)

    if not catalog.delete(app.id, secret_id, caller.user.id):
        return Response(status_code=204)

    return JSONResponse(
        secret_view(*catalog.get(app.id, secret_id)).model_dump(mode="json"),
        status_code=409,
    )

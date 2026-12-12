"""The runtime read: an application presents its runtime token as `Authorization: Bearer apsr_...` and gets the secrets of the token's app and scope, read through the backend by the platform. No session and no API token reach these routes; each token is rate limited and every read is logged."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.api.client_address import client_ip
from app.api.dependencies import DbDep, OrganizationDirectoryDep
from app.api.ratelimit import RateLimiter
from app.core.errors import ServiceError
from app.modules.services.api import AppServicesDep
from app.modules.services.api.secrets.dependencies import (
    RuntimeTokensDep,
    factory_for,
)
from app.modules.services.schemas.secrets import RuntimeSecrets
from app.modules.services.services.secrets import (
    KIND,
    BackendUnavailable,
    RuntimeAddressRefused,
    RuntimeRateLimited,
    RuntimeRead,
    RuntimeReader,
    RuntimeTokenInvalid,
    digest_of,
    runtime_secrets_view,
)
from app.services.organization.directory import OrganizationDirectory
from app.shared.db import DbSession

router = APIRouter(prefix="/api/v1/runtime", tags=["runtime"])

LIMITER = RateLimiter("runtime-read", 120, 60)
NO_STORE = {"Cache-Control": "no-store"}


def bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")

    return header[7:].strip() if header.lower().startswith("bearer ") else ""


def _failed(failure: ServiceError, detail: str) -> JSONResponse:
    """The refusal as an answer rather than a raise, so the request still commits what it logged."""
    return JSONResponse(
        {"detail": {"code": failure.code, "detail": detail}},
        status_code=failure.status,
        headers=NO_STORE,
    )


def _answer(
    request: Request,
    db: DbSession,
    tokens: RuntimeTokensDep,
    services: AppServicesDep,
    directory: OrganizationDirectory,
    name: str | None,
) -> JSONResponse:
    token = bearer(request)

    if not LIMITER.allow(digest_of(token)):
        raise RuntimeRateLimited("too many runtime reads with this token: slow down")

    row = tokens.live(token)
    address = client_ip(request)

    if not tokens.admits(row, address):
        detail = "this runtime token may not be read from this address"

        return _failed(RuntimeAddressRefused(detail), detail)

    tokens.used(row, address)

    services.require(row.app_id, KIND)
    organization = directory.organization(row.organization_id)

    if organization is None:
        raise RuntimeTokenInvalid("missing, unknown or revoked runtime token")

    reader = RuntimeReader(db, factory_for(request, organization))
    read: RuntimeRead = reader.all(row) if name is None else reader.one(row, name)

    if read.error:
        return _failed(BackendUnavailable(read.error), read.error)

    return JSONResponse(
        runtime_secrets_view(row, read).model_dump(mode="json"), headers=NO_STORE
    )


@router.get("/secrets", response_model=RuntimeSecrets)
def read_runtime_secrets(
    request: Request,
    db: DbDep,
    tokens: RuntimeTokensDep,
    services: AppServicesDep,
    directory: OrganizationDirectoryDep,
) -> JSONResponse:
    """Every secret applied to the token's scope, with its value; a value the backend did not answer makes the call 502 with the reason."""
    return _answer(request, db, tokens, services, directory, None)


@router.get("/secrets/{name}", response_model=RuntimeSecrets)
def read_runtime_secret(
    name: str,
    request: Request,
    db: DbDep,
    tokens: RuntimeTokensDep,
    services: AppServicesDep,
    directory: OrganizationDirectoryDep,
) -> JSONResponse:
    """The one secret `name` in the token's scope, in the same shape as the list; 404 when it is not applied there."""
    return _answer(request, db, tokens, services, directory, name)

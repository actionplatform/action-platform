"""Connecting a code host or a service (Sentry) with OAuth: start, callback, disconnect."""

from fastapi import APIRouter, HTTPException, Request

from app.api.dependencies import (
    CallerDep,
    ConnectionProvidersDep,
    HostProvidersDep,
    IntegrationsDep,
    OrgDep,
    allowed,
    get_state_signer,
    local_path,
    public_origin,
)
from app.schemas import integrations as schemas
from app.services.integrations.connections import ConnectionConnector
from app.services.integrations.hosts import HostConnectError, HostConnector
from app.services.integrations.hosts.scopes import scopes_for
from app.services.templates import TemplateRepos

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/oauth/{provider}/start")
def oauth_start(
    provider: str,
    body: schemas.OAuthStartRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
    services: ConnectionProvidersDep,
) -> schemas.OAuthStarted:
    if provider not in providers and provider not in services:
        raise HTTPException(404, "unknown provider")

    allowed(caller, org, "connect.manage")
    app = writes.oauth_app(org.id, provider)
    label = (
        services.get(provider).label
        if provider in services
        else providers.get(provider).label
    )

    if app is None:
        raise HTTPException(400, f"{label} OAuth app is not configured")

    origin = public_origin(request, body.origin)
    state = get_state_signer(request).sign(
        org.id, local_path(body.return_to), caller.user.id
    )

    if provider in services:
        service = services.get(provider)

        return schemas.OAuthStarted(
            url=service.authorize_url(
                app, origin, state, scopes_for(provider, service.scopes)
            )
        )

    return schemas.OAuthStarted(
        url=providers.get(provider).authorize_url(app, origin, state)
    )


@router.post("/oauth/{provider}/callback")
def oauth_callback(
    provider: str,
    body: schemas.OAuthCallbackRequest,
    request: Request,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
    services: ConnectionProvidersDep,
) -> schemas.OAuthFinished:
    if provider not in providers and provider not in services:
        raise HTTPException(404, "unknown provider")

    state = get_state_signer(request).verify(body.state, caller.user.id)
    installed = provider == "github" and bool(body.installation_id)

    if state is None and not installed:
        raise HTTPException(400, "invalid or expired state")

    if state is not None:
        org = caller.member_of(state["orgId"])

        return_to = state["returnTo"]
    else:
        org = caller.organization

        return_to = "/settings"

    if org is None:
        raise HTTPException(403, "no organization")

    allowed(caller, org, "connect.manage")
    origin = public_origin(request, body.origin)

    if body.error:
        return schemas.OAuthFinished(
            return_to=return_to,
            query={"oauth_error": body.error_description or body.error},
        )

    if not body.code:
        return schemas.OAuthFinished(
            return_to=return_to, query={"oauth_error": "no code from the provider"}
        )

    try:
        if provider in services:
            ConnectionConnector(writes, services).finish(
                org, provider, origin, body.code, caller.user.id
            )
        else:
            HostConnector(writes, providers).finish(
                org, provider, origin, body.code, body.installation_id
            )
    except HostConnectError as e:
        return schemas.OAuthFinished(return_to=return_to, query={"oauth_error": str(e)})

    return schemas.OAuthFinished(return_to=return_to, query={"connected": provider})


@router.delete("/oauth/{provider}/hosts/{login}", status_code=204)
def disconnect_oauth_host(
    provider: str,
    login: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.remove_oauth_host(org.id, provider, login)
    TemplateRepos.forget(org.id)

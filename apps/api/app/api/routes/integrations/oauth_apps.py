"""The OAuth apps (client id and secret per provider) each organization connects its code hosts and services with."""

from fastapi import APIRouter

from app.api.dependencies import (
    CallerDep,
    ConnectionProvidersDep,
    HostProvidersDep,
    IntegrationsDep,
    OrgDep,
    allowed,
)
from app.schemas import integrations as schemas
from app.services.integrations.hosts.github_app import install_new_url
from app.services.integrations.hosts.scopes import scopes_for

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.get("/oauth/apps")
def oauth_apps(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
    services: ConnectionProvidersDep,
) -> list[schemas.OAuthAppRow]:
    """The organization's own OAuth apps, one per provider (`connect.manage`)."""
    allowed(caller, org, "connect.manage")
    rows = []

    for provider, app in writes.oauth_apps(org.id).items():
        host = (
            services.get(provider) if provider in services else providers.get(provider)
        )
        rows.append(
            schemas.OAuthAppRow(
                provider=provider,
                label=host.label,
                configured=app is not None,
                client_id=app.client_id if app else None,
                base_url=app.base_url if app else None,
                slug=app.slug if app else None,
                has_app_key=writes.app_key(org.id, provider) is not None,
                scopes=scopes_for(provider, host.scopes),
                callback_hint=host.callback_hint,
                owner_avatar=app.owner_avatar_url if app else None,
                html_url=app.html_url if app else None,
                install_new_url=install_new_url(app.slug)
                if app and app.slug and provider == "github"
                else None,
            )
        )

    return rows


@router.put("/oauth/apps/{provider}", status_code=204)
def save_oauth_app(
    provider: str,
    body: schemas.OAuthAppRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.save_oauth_app(
        org.id, provider, body.client_id, body.client_secret, body.base_url
    )


@router.delete("/oauth/apps/{provider}", status_code=204)
def clear_oauth_app(
    provider: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> None:
    allowed(caller, org, "connect.manage")
    writes.clear_oauth_app(org.id, provider)

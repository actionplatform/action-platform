"""Deliveries from the code host, and the URL and secret each host signs them with."""

from fastapi import APIRouter, Request

from action_platform.runtime.settings import settings
from app.api.dependencies import (
    CallerDep,
    IntegrationsDep,
    OrgDep,
    WebhooksDep,
    allowed,
)
from app.core.shared.clock import now
from app.repositories.integrations.oauth_apps import WEBHOOK_SECRET_OVERLAP
from app.schemas import integrations as schemas
from app.services.organization.audit import AuditKind, AuditTrail

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/webhooks/github-app", status_code=202)
async def receive_app(
    request: Request, webhooks: WebhooksDep
) -> schemas.WebhookReceived:
    """Each organization's GitHub App calls this for every installation; the app id and the signature are the only credentials."""
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    result = webhooks.receive_app(headers, body)

    return schemas.WebhookReceived(**result)


@router.post("/webhooks/{host_id}", status_code=202)
async def receive(
    host_id: str, request: Request, webhooks: WebhooksDep
) -> schemas.WebhookReceived:
    """The code host calls this; the signature or token in the headers is the only credential."""
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    result = webhooks.receive(host_id, headers, body)

    return schemas.WebhookReceived(**result)


@router.get("/hosts/{host_id}/webhook")
def webhook(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.WebhookInfo:
    allowed(caller, org, "org.manage")
    host = writes.host(org.id, host_id)

    return schemas.WebhookInfo(
        url=f"{settings.api.public_url.rstrip('/')}/api/webhooks/{host_id}",
        configured=bool(host and host.webhook_secret_encrypted),
        kind=host.kind if host else "",
    )


@router.post("/hosts/{host_id}/webhook", status_code=201)
def rotate_webhook(
    host_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.WebhookSecret:
    """A new secret; the old one stops verifying at once. Shown this once."""
    allowed(caller, org, "org.manage")
    secret = writes.rotate_webhook_secret(org.id, host_id)
    host = writes.host(org.id, host_id)

    return schemas.WebhookSecret(
        url=f"{settings.api.public_url.rstrip('/')}/api/webhooks/{host_id}",
        secret=secret,
        kind=host.kind if host else "",
    )


@router.get("/oauth/apps/github/webhook")
def app_webhook(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.WebhookInfo:
    allowed(caller, org, "org.manage")

    return schemas.WebhookInfo(
        url=f"{settings.api.public_url.rstrip('/')}/api/webhooks/github-app",
        configured=writes.app_webhook_secret(org.id, "github") is not None,
        kind="github",
        shared=writes.shares_app(org.id, "github"),
    )


@router.post("/oauth/apps/github/webhook", status_code=201)
def rotate_app_webhook(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.WebhookSecret:
    """A new secret for the organization's GitHub App, and for every organization that keeps the same app, since GitHub holds one secret per app. The secret each had keeps verifying until the overlap ends, so deliveries go on while the new one is set on GitHub. Shown this once."""
    allowed(caller, org, "org.manage")
    secret, reached = writes.rotate_app_webhook_secret(org.id, "github")
    trail = AuditTrail(writes.db)
    valid_until = now() + WEBHOOK_SECRET_OVERLAP
    others = [
        organization_id for organization_id in reached if organization_id != org.id
    ]

    trail.record(
        org.id,
        AuditKind.WEBHOOK_SECRET_ROTATED,
        caller.user.id,
        "github app webhook secret",
        shared_with=len(others),
        previous_valid_until=valid_until,
    )

    for organization_id in others:
        trail.record(
            organization_id,
            AuditKind.WEBHOOK_SECRET_ROTATED,
            None,
            "github app webhook secret",
            by_shared_app=True,
            previous_valid_until=valid_until,
        )

    return schemas.WebhookSecret(
        url=f"{settings.api.public_url.rstrip('/')}/api/webhooks/github-app",
        secret=secret,
        kind="github",
        shared_with=len(others),
        previous_valid_until=valid_until,
    )

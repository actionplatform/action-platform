"""GitHub Apps: created from a manifest, installed on an account."""

import re

from fastapi import APIRouter, HTTPException, Request

from action_platform.core.exception import ActionPlatformError
from app.api.dependencies import (
    CallerDep,
    HostProvidersDep,
    IntegrationsDep,
    OrgDep,
    allowed,
    get_state_signer,
    local_path,
    public_origin,
)
from app.schemas import integrations as schemas
from app.services.integrations.hosts import HostConnectError, HostConnector

GITHUB_LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")

GITHUB_APP_DELETED = "the GitHub App was deleted on GitHub; create it again"

router = APIRouter(prefix="/api/v1", tags=["management"])


@router.post("/oauth/github/install")
def github_install(
    body: schemas.OAuthStartRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
) -> schemas.OAuthStarted:
    allowed(caller, org, "connect.manage")
    app = writes.oauth_app(org.id, "github")

    if app is None or not app.slug:
        raise HTTPException(400, "GitHub App is not configured")

    if providers.github.app_exists(app.slug) is False:
        writes.clear_oauth_app(org.id, "github")
        writes.db.commit()

        raise HTTPException(409, GITHUB_APP_DELETED)

    state = get_state_signer(request).sign(
        org.id, local_path(body.return_to), caller.user.id
    )

    return schemas.OAuthStarted(
        url=f"https://github.com/apps/{app.slug}/installations/select_target?state={state}"
    )


@router.get("/integrations/github/installations")
def github_installations(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
) -> list[schemas.InstallationRow]:
    """Every installation of the organization's GitHub App, read with the app's own token (`connect.manage`)."""
    allowed(caller, org, "connect.manage")
    key = writes.app_key(org.id, "github")

    if key is None:
        raise HTTPException(400, "GitHub App is not configured")

    try:
        owners = providers.github.app_installations(key)
    except ActionPlatformError as e:
        raise HTTPException(502, str(e)) from e

    return [schemas.InstallationRow(**o.as_dict()) for o in owners]


@router.get("/integrations/github/installations/version")
def github_installations_version(
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
) -> schemas.InstallationsVersion:
    """Moves on with every installation delivery from the GitHub App; the page polls it instead of GitHub (`connect.manage`)."""
    allowed(caller, org, "connect.manage")

    return schemas.InstallationsVersion(
        version=writes.installations_version(org.id, "github")
    )


@router.post("/oauth/github/manifest")
def github_manifest(
    body: schemas.GitHubAppManifestRequest,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
) -> schemas.Manifest:
    allowed(caller, org, "connect.manage")
    origin = public_origin(request, body.origin)

    if writes.app_key(org.id, "github") is not None:
        app = writes.oauth_app(org.id, "github")

        if (
            app is None
            or not app.slug
            or providers.github.app_exists(app.slug) is not False
        ):
            raise HTTPException(409, "a GitHub app is already configured")

        writes.clear_oauth_app(org.id, "github")

    return_to = local_path(body.return_to)
    state = get_state_signer(request).sign(org.id, return_to, caller.user.id)
    github_org = (body.github_org or "").strip()

    if github_org and not GITHUB_LOGIN.match(github_org):
        raise HTTPException(400, "github_org must be a GitHub organization login")

    target = (
        f"https://github.com/organizations/{github_org}/settings/apps/new"
        if github_org
        else "https://github.com/settings/apps/new"
    )

    return schemas.Manifest(
        target=f"{target}?state={state}",
        state=state,
        manifest=providers.github.manifest(
            origin, body.host, return_to, org.slug or org.id
        ),
    )


@router.post("/oauth/github/manifest/callback")
def github_manifest_callback(
    body: schemas.ManifestCallbackRequest,
    request: Request,
    caller: CallerDep,
    writes: IntegrationsDep,
    providers: HostProvidersDep,
) -> schemas.OAuthFinished:
    state = get_state_signer(request).verify(body.state, caller.user.id)

    if state is None:
        raise HTTPException(400, "invalid or expired state")

    org = caller.member_of(state["orgId"])

    if org is None:
        raise HTTPException(403, "no organization")

    allowed(caller, org, "connect.manage")

    if not body.code:
        return schemas.OAuthFinished(
            return_to=state["returnTo"], query={"oauth_error": "GitHub sent no code"}
        )

    try:
        slug = HostConnector(writes, providers).create_github_app(org.id, body.code)
    except HostConnectError as e:
        return schemas.OAuthFinished(
            return_to=state["returnTo"], query={"oauth_error": str(e)}
        )

    return schemas.OAuthFinished(
        return_to=state["returnTo"], query={"github_app": slug, "step": "install"}
    )

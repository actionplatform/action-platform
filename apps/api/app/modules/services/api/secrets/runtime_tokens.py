"""An app's runtime tokens: each reads the app's secrets in one scope, read-only, through the platform. Listing takes `secrets.view` on the app's project; issuing and revoking take `secrets.token` on its project and the secrets service enabled on the app. The token is answered once, when issued."""

from fastapi import APIRouter, Response

from app.api.dependencies import CallerDep, OrgDep, ProjectDirectoryDep, permitted
from app.modules.services.api import BASE, AppServicesDep, app_at
from app.modules.services.api.secrets.dependencies import RuntimeTokensDep
from app.modules.services.schemas.secrets import (
    RuntimeTokenIssued,
    RuntimeTokenRequest,
    RuntimeTokens,
)
from app.modules.services.services.secrets import (
    KIND,
    token_issued_view,
    token_view,
)

router = APIRouter(prefix="/api/v1", tags=["services"])

TOKENS = BASE + "/secrets/runtime-tokens"
VIEW = "secrets.view"
TOKEN = "secrets.token"


@router.get(TOKENS)
def list_runtime_tokens(
    project_id: str,
    app_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    tokens: RuntimeTokensDep,
) -> RuntimeTokens:
    """The app's runtime tokens, newest first, revoked ones included; never the token itself."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, VIEW)

    return RuntimeTokens(items=[token_view(row) for row in tokens.of_app(app.id)])


@router.post(TOKENS, status_code=201)
def issue_runtime_token(
    project_id: str,
    app_id: str,
    body: RuntimeTokenRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    services: AppServicesDep,
    tokens: RuntimeTokensDep,
) -> RuntimeTokenIssued:
    """A token that reads the app's secrets in `scope`. `token` is in this answer only: the platform keeps its digest."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, TOKEN)
    services.require(app.id, KIND)

    return token_issued_view(*tokens.issue(org.id, app.id, body, caller.user.id))


@router.delete(TOKENS + "/{token_id}", status_code=204)
def revoke_runtime_token(
    project_id: str,
    app_id: str,
    token_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    tokens: RuntimeTokensDep,
) -> Response:
    """Revoke the token for good: the next runtime call with it answers 401. Revoking it again changes nothing."""
    project, app = app_at(writes, caller, org, project_id, app_id)
    permitted(caller, project, TOKEN)
    tokens.revoke(app.id, token_id)

    return Response(status_code=204)

"""Whether a plugin's connection really works for this organization: the last check, a new one on demand."""

from fastapi import APIRouter, Request

from app.api.dependencies import CallerDep, OrgDep, allowed
from app.api.dependencies.briefs import brief_answer
from app.api.dependencies.typed import ConnectionChecksDep
from app.schemas.integrations import ConnectionFixPromptView, ConnectionResult
from app.services.integrations.plugins.prompt import (
    ConnectionFixPrompt,
    masked,
    plugin_of,
)

router = APIRouter(prefix="/api/v1/connections/deploy", tags=["plugins"])


@router.get("")
def last_checks(
    org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> list[ConnectionResult]:
    return [ConnectionResult(**row) for row in checks.all(org.id)]


@router.get("/{plugin}/check")
def last_check(
    plugin: str, org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> ConnectionResult:
    return ConnectionResult(**checks.last(org.id, plugin))


@router.get(
    "/{plugin}/prompt",
    response_model=ConnectionFixPromptView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def fix_prompt(
    plugin: str,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    checks: ConnectionChecksDep,
):
    """A self-contained Markdown brief to make the plugin's connection pass its check, from its last result: text/markdown, or `{markdown}` when the caller accepts JSON. Secrets are never in it."""
    loaded = plugin_of(plugin)
    prompt = ConnectionFixPrompt(org.slug or org.id, checks.identity.issuer_url)
    markdown = prompt.build(
        loaded, checks.last(org.id, plugin), checks.secrets(org.id, plugin)
    )

    return brief_answer(request, markdown, ConnectionFixPromptView)


@router.post("/{plugin}/check")
def check(
    plugin: str, org: OrgDep, caller: CallerDep, checks: ConnectionChecksDep
) -> ConnectionResult:
    """Asks the plugin's service with this organization's options and identity, within a short timeout, and keeps the answer; the connection's secrets are masked in it."""
    allowed(caller, org, "connect.manage")
    result = checks.run(org, plugin)

    return ConnectionResult(**masked(result, checks.secrets(org.id, plugin)))

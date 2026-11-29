"""AI settings of the organization: opt-in, provider, model, the write-only key and the monthly token limit."""

from fastapi import APIRouter, Request

from app.api.dependencies import CallerDep, DbDep, OrgDep, allowed
from app.repositories.ai import AiStore
from app.schemas import ai as schemas
from app.services.ai import AiSettingsService

router = APIRouter(prefix="/api/v1", tags=["management"])


def _service(request: Request, db: DbDep) -> AiSettingsService:
    return AiSettingsService(AiStore(db, request.app.state.sealer))


def _actor(caller: CallerDep) -> str:
    return caller.user.name or caller.user.email


@router.get("/settings/ai")
def ai_settings(
    request: Request, org: OrgDep, caller: CallerDep, db: DbDep
) -> schemas.AiSettingsView:
    """Every member reads whether AI is on and which model answers; the key never leaves the platform."""
    return schemas.AiSettingsView(**_service(request, db).view(org.id))


@router.put("/settings/ai")
def set_ai_settings(
    body: schemas.AiSettingsUpdate,
    request: Request,
    org: OrgDep,
    caller: CallerDep,
    db: DbDep,
) -> schemas.AiSettingsView:
    """Opt in or out, pick the provider and model, set the monthly token limit; `api_key` replaces the stored key when given."""
    allowed(caller, org, "org.manage")
    view = _service(request, db).update(org.id, _actor(caller), body)
    db.commit()

    return schemas.AiSettingsView(**view)


@router.delete("/settings/ai/key")
def remove_ai_key(
    request: Request, org: OrgDep, caller: CallerDep, db: DbDep
) -> schemas.AiSettingsView:
    """Forget the key; AI turns off until a new one is set."""
    allowed(caller, org, "org.manage")
    view = _service(request, db).remove_key(org.id, _actor(caller))
    db.commit()

    return schemas.AiSettingsView(**view)

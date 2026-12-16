"""The organization's secrets policy: the longest a runtime token may live. Reading and changing it take `settings.manage`."""

from fastapi import APIRouter

from app.api.dependencies import CallerDep, OrgDep, allowed
from app.modules.services.api.secrets.dependencies import PoliciesDep
from app.modules.services.schemas.secrets import SecretPolicyRequest, SecretPolicyView
from app.modules.services.services.secrets import policy_view

router = APIRouter(prefix="/api/v1/services/secrets", tags=["services"])

MANAGE = "settings.manage"


@router.get("/policy")
def read_secret_policy(
    org: OrgDep, caller: CallerDep, policies: PoliciesDep
) -> SecretPolicyView:
    """The organization's maximum runtime token lifetime; null when tokens may live until revoked."""
    allowed(caller, org, MANAGE)

    return policy_view(policies.of(org.id))


@router.put("/policy")
def set_secret_policy(
    body: SecretPolicyRequest, org: OrgDep, caller: CallerDep, policies: PoliciesDep
) -> SecretPolicyView:
    """Cap the lifetime of runtime tokens issued from now on; tokens already issued keep their expiry."""
    allowed(caller, org, MANAGE)

    return policy_view(
        policies.put(org.id, body.runtime_token_max_days, caller.user.id)
    )

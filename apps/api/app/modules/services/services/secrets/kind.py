"""The secrets kind, as the services module's registry knows it: run by the platform, not turned off while the app keeps a secret, and handing every deploy of the app a runtime token."""

from __future__ import annotations

from app.core.errors import Conflict
from app.modules.services import ServiceKind
from app.modules.services.repositories.secrets import SecretStore
from app.modules.services.services.secrets.runtime.deploy import DeployTokens
from app.shared.db import DbSession

KIND = "secrets"
PROVIDER = "platform"


def keeps_no_secret(db: DbSession, app_id: str) -> None:
    count = SecretStore(db).count_of_app(app_id)

    if count:
        raise Conflict(
            f"the app still keeps {count} secret(s): delete them before disabling the service"
        )


def counts(db: DbSession, app_id: str) -> dict[str, int]:
    store = SecretStore(db)

    return {
        "secrets": store.count_of_app(app_id),
        "scopes": store.scope_count_of_app(app_id),
    }


SECRETS = ServiceKind(
    KIND,
    "Secrets",
    "Secrets kept in the organization's backend, applied per scope and read at runtime only through the platform.",
    (PROVIDER,),
    keeps_no_secret,
    DeployTokens(KIND),
    counts,
    "secrets.view",
)

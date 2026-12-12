"""The secrets kind, as the services module's registry knows it: run by the platform, and not turned off while the app keeps a secret."""

from __future__ import annotations

from app.core.errors import Conflict
from app.modules.services import ServiceKind
from app.modules.services.secrets.repositories import SecretStore
from app.shared.db import DbSession

KIND = "secrets"
PROVIDER = "platform"


def keeps_no_secret(db: DbSession, app_id: str) -> None:
    count = SecretStore(db).count_of_app(app_id)

    if count:
        raise Conflict(
            f"the app still keeps {count} secret(s): delete them before disabling the service"
        )


SECRETS = ServiceKind(
    KIND,
    "Secrets",
    "Secrets kept in the organization's backend, applied per scope and read at runtime only through the platform.",
    (PROVIDER,),
    keeps_no_secret,
)

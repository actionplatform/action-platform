"""Services: what an app enables on the platform (secrets first), the kind registry each kind joins and the record of what each app enabled; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.services.models import AppService
    from app.modules.services.services import (
        AppServicesService,
        DeployGrant,
        ServiceDisabled,
        ServiceKind,
        register_kind,
    )

LAZY = {
    "AppService": "app.modules.services.models",
    "AppServicesService": "app.modules.services.services",
    "DeployGrant": "app.modules.services.services",
    "ServiceDisabled": "app.modules.services.services",
    "ServiceKind": "app.modules.services.services",
    "register_kind": "app.modules.services.services",
}

__all__ = [
    "AppService",
    "AppServicesService",
    "DeployGrant",
    "ServiceDisabled",
    "ServiceKind",
    "register_kind",
]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value

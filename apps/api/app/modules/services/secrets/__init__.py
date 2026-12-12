"""Secrets: a service an app enables, its catalog per scope, the organization's connections to the backend plugins and the access log; it joins the services registry when imported. The rest of the API reaches it through `app.modules.services`."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

from app.modules.services import register_kind
from app.modules.services.secrets.services.kind import SECRETS

if TYPE_CHECKING:
    from app.modules.services.secrets.models import SecretConnection
    from app.modules.services.secrets.services import SecretsCatalog

register_kind(SECRETS)

LAZY = {
    "SecretConnection": "app.modules.services.secrets.models",
    "SecretsCatalog": "app.modules.services.secrets.services",
}

__all__ = ["SECRETS", "SecretConnection", "SecretsCatalog"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value

"""Hub: the skills, plugins and assets an organization publishes, versions and installs; the one import the rest of the API makes."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.hub.models import Kind, Visibility
    from app.modules.hub.repositories import BlobStore, DatabaseBlobStore

LAZY = {
    "Kind": "app.modules.hub.models",
    "Visibility": "app.modules.hub.models",
    "BlobStore": "app.modules.hub.repositories",
    "DatabaseBlobStore": "app.modules.hub.repositories",
}

__all__ = ["BlobStore", "DatabaseBlobStore", "Kind", "Visibility"]


def __getattr__(name: str) -> Any:
    if name not in LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(LAZY[name]), name)
    globals()[name] = value

    return value

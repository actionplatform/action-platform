"""The registry of apps this process runs on, as the API wires it."""

from app.repositories.workspace.registry import Registry
from app.repositories.workspace.source import configure_registry, get_registry

__all__ = ["Registry", "configure_registry", "get_registry"]

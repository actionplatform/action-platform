"""Scopes: the rows that say where an app's releases are deployed, and how healthy each is."""

from app.repositories.scopes.health import ScopeHealthStore
from app.repositories.scopes.store import ScopeStore

__all__ = ["ScopeHealthStore", "ScopeStore"]

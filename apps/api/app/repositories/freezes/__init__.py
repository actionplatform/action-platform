"""Freezes: the windows during which production deploys are held, and the organization's time zone they are read in."""

from app.repositories.freezes.store import FreezeStore

__all__ = ["FreezeStore"]

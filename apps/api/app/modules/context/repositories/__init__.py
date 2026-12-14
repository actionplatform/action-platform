"""The context entries' data access."""

from app.modules.context.repositories.entries import (
    PROPOSED,
    SAVED,
    EntryStore,
    Owner,
)

__all__ = ["PROPOSED", "SAVED", "EntryStore", "Owner"]

"""The platform events' data access."""

from app.modules.events.repositories.events import EventStore
from app.modules.events.repositories.recorder import WATCHED, install

__all__ = ["WATCHED", "EventStore", "install"]

"""Platform events over HTTP: the router the app mounts."""

from app.modules.events.api import stream as stream_routes

__all__ = ["stream_routes"]

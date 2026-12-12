"""The secrets service over HTTP: the routers the app mounts."""

from app.modules.services.secrets.api import (
    connections as connections_routes,
    secrets as secrets_routes,
)

__all__ = ["connections_routes", "secrets_routes"]

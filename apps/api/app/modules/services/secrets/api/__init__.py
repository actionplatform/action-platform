"""The secrets service over HTTP: the routers the app mounts."""

from app.modules.services.secrets.api import (
    connections as connections_routes,
    runtime as runtime_routes,
    runtime_tokens as runtime_tokens_routes,
    secrets as secrets_routes,
)

__all__ = [
    "connections_routes",
    "runtime_routes",
    "runtime_tokens_routes",
    "secrets_routes",
]

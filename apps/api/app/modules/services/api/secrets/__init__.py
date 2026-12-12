"""The secrets service over HTTP: the routers the app mounts."""

from app.modules.services.api.secrets import (
    catalog as secrets_routes,
    connections as connections_routes,
    policy as policy_routes,
    runtime as runtime_routes,
    runtime_tokens as runtime_tokens_routes,
)

__all__ = [
    "connections_routes",
    "policy_routes",
    "runtime_routes",
    "runtime_tokens_routes",
    "secrets_routes",
]

"""The services module over HTTP: the routers the app mounts, and what a kind's routes declare to find the app they act on."""

from app.modules.services.api import app_services as app_services_routes
from app.modules.services.api.dependencies import BASE, AppServicesDep, app_at
from app.modules.services.api.secrets import (
    connections_routes as secret_connections_routes,
    policy_routes as secret_policy_routes,
    runtime_routes as secrets_runtime_routes,
    runtime_tokens_routes,
    secrets_routes,
)

__all__ = [
    "BASE",
    "AppServicesDep",
    "app_at",
    "app_services_routes",
    "runtime_tokens_routes",
    "secret_connections_routes",
    "secret_policy_routes",
    "secrets_routes",
    "secrets_runtime_routes",
]

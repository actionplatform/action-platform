"""The services module over HTTP: the router the app mounts, and what a kind's routes declare to find the app they act on."""

from app.modules.services.api import app_services as app_services_routes
from app.modules.services.api.dependencies import BASE, AppServicesDep, app_at

__all__ = ["BASE", "AppServicesDep", "app_at", "app_services_routes"]

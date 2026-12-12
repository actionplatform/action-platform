"""The tables the services module owns."""

from app.modules.services.models.app_services import AppService
from app.modules.services.models.schema import SCHEMA

__all__ = ["SCHEMA", "AppService"]

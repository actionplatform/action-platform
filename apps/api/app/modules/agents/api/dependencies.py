"""The agent sessions service a route declares."""

from typing import Annotated

from fastapi import Depends

from app.api.dependencies.services import get_db
from app.modules.agents.services import AgentSettingsService, SessionsService
from app.modules.context import ContextService
from app.shared.db import DbSession


def get_sessions(db: DbSession = Depends(get_db)) -> SessionsService:
    return SessionsService(db)


SessionsDep = Annotated[SessionsService, Depends(get_sessions)]


def get_settings(db: DbSession = Depends(get_db)) -> AgentSettingsService:
    return AgentSettingsService(db)


SettingsDep = Annotated[AgentSettingsService, Depends(get_settings)]


def get_context(db: DbSession = Depends(get_db)) -> ContextService:
    return ContextService(db)


ContextDep = Annotated[ContextService, Depends(get_context)]

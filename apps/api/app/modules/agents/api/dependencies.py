"""The agent sessions service a route declares."""

from typing import Annotated

from fastapi import Depends

from app.api.dependencies.services import get_db
from app.modules.agents.services import SessionsService
from app.shared.db import DbSession


def get_sessions(db: DbSession = Depends(get_db)) -> SessionsService:
    return SessionsService(db)


SessionsDep = Annotated[SessionsService, Depends(get_sessions)]

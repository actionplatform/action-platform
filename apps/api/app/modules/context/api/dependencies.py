"""The context service a route declares."""

from typing import Annotated

from fastapi import Depends

from app.api.dependencies.services import get_db
from app.modules.context.services import ContextService
from app.shared.db import DbSession


def get_context(db: DbSession = Depends(get_db)) -> ContextService:
    return ContextService(db)


ContextDep = Annotated[ContextService, Depends(get_context)]

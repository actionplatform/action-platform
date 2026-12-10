"""Context entries: what people wrote down about an app or a project."""

from app.modules.context.services.entries import (
    MAX_BODY,
    BodyTooLarge,
    ContextService,
    Owner,
)

__all__ = ["MAX_BODY", "BodyTooLarge", "ContextService", "Owner"]

"""What every directory module shares: the session, the sealer, the error and the constants."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import TypeVar

from sqlalchemy import CursorResult, Executable
from sqlalchemy.orm import Session as DbSession

from action_platform.core.exception import ActionPlatformError
from app.core.auth.crypto import Sealer

DEFAULT_GIT_AUTHOR = ("Action Platform", "cloud@actionplatform.io")
REFRESH_MARGIN = timedelta(seconds=60)
INVITATION_TTL = timedelta(days=7)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
GIT_URL = re.compile(r"^(https?://|git@|ssh://|file://)")
PROVIDERS = ("github", "gitlab", "bitbucket", "sentry")
HOST_KINDS = ("github", "gitlab", "bitbucket", "generic")
CI_HOST_KINDS = ("jenkins",)
CI_HOST_LABELS = {"jenkins": "Jenkins"}
HOST_LABELS = {
    "github": "GitHub",
    "gitlab": "GitLab",
    "bitbucket": "Bitbucket",
    "generic": "Git",
}


Row = TypeVar("Row")


class DirectoryError(ActionPlatformError):
    pass


def row_of(db: DbSession, model: type[Row], key: str) -> Row:
    """The row of `model` with primary key `key`; one that is gone is an error."""
    row = db.get(model, key)

    if row is None:
        raise DirectoryError(f"{model.__name__.lower()} {key} not found")

    return row


def affected(db: DbSession, statement: Executable) -> int:
    """How many rows an UPDATE or DELETE touched."""
    result = db.execute(statement)

    return result.rowcount if isinstance(result, CursorResult) else 0


class DirectoryBase:
    def __init__(self, db: DbSession, sealer: Sealer | None = None) -> None:
        self.db = db
        self.sealer = sealer

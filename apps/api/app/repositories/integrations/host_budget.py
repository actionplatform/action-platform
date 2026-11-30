"""What the platform remembers of the code-host API: the last answer of an endpoint with its validators, and the quota a credential has left."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from action_platform.core.rest import Cached, Limit
from app.core.db.models import HostBudget, HostResponse, now
from app.repositories.base import affected

RESERVE = 50


class ResponseStore:
    """Answers are kept in memory while the work runs and written by `flush` once it is done, so storing one never opens a session."""

    def __init__(self, database: Any, app_id: str) -> None:
        self.database = database
        self.app_id = app_id
        self.pending: dict[str, Cached] = {}

    def load(self, url: str) -> Cached | None:
        key = _key(url)

        if key in self.pending:
            return self.pending[key]

        with self.database.session() as s:
            row = s.get(HostResponse, (self.app_id, key))

            if row is None:
                return None

            return Cached(row.etag, row.last_modified, json.loads(row.body))

    def store(self, url: str, cached: Cached) -> None:
        self.pending[_key(url)] = cached

    def flush(self) -> None:
        for key, cached in self.pending.items():
            values = {
                "etag": cached.etag,
                "last_modified": cached.last_modified,
                "body": json.dumps(cached.body),
            }
            _upsert(self.database, HostResponse, (self.app_id, key), values)

        self.pending = {}


class QuotaMeter:
    """Keeps the freshest quota the answers reported and writes it once, when the work is done."""

    def __init__(self, database: Any, host_key: str) -> None:
        self.database = database
        self.host_key = host_key
        self.latest: Limit | None = None

    def observe(self, limit: Limit) -> None:
        self.latest = limit

    def flush(self) -> None:
        if self.latest is None:
            return

        _upsert(
            self.database,
            HostBudget,
            self.host_key,
            {
                "remaining": self.latest.remaining,
                "quota": self.latest.limit,
                "reset_at": self.latest.reset_at,
            },
        )

        self.latest = None


def blocked_until(database: Any, host_key: str, at: datetime) -> datetime | None:
    """When the credential's quota comes back, if it is spent or nearly so right now."""
    with database.session() as s:
        row = s.get(HostBudget, host_key)

    if row is None or row.reset_at is None or row.reset_at <= at:
        return None

    if row.remaining is not None and row.remaining <= RESERVE:
        return row.reset_at

    return None


def _upsert(database: Any, model: Any, key: Any, values: dict[str, Any]) -> None:
    """Write one row by primary key; a concurrent writer that inserted it first turns the insert into an update."""
    for attempt in range(2):
        with database.session() as s:
            row = s.get(model, key)

            if row is None:
                ids = dict(
                    zip(
                        _primary_key(model),
                        key if isinstance(key, tuple) else (key,),
                        strict=True,
                    )
                )
                row = model(**ids)
                s.add(row)

            for name, value in values.items():
                setattr(row, name, value)

            setattr(row, _stamp(model), now())

            try:
                s.commit()
                return
            except IntegrityError:
                s.rollback()

                if attempt:
                    raise


def forget_responses(db: DbSession, before: datetime) -> int:
    """Delete the cached answers stored before `before`; how many went."""
    return affected(db, delete(HostResponse).where(HostResponse.stored_at < before))


def _primary_key(model: Any) -> list[str]:
    return [c.key for c in model.__mapper__.primary_key]


def _stamp(model: Any) -> str:
    return "stored_at" if model is HostResponse else "observed_at"


def host_key_of(organization_id: str | None, source_host_id: str | None) -> str:
    return source_host_id or f"organization:{organization_id}"


def _key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()

"""What the platform remembers of the code-host API: the last answer of an endpoint with its validators, and the quota a credential has left."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Optional

from action_platform.core.rest import Cached, Limit

from app.core.db.models import HostBudget, HostResponse, now

RESERVE = 50


class ResponseStore:
    def __init__(self, database: Any, app_id: str) -> None:
        self.database = database
        self.app_id = app_id

    def load(self, url: str) -> Optional[Cached]:
        with self.database.session() as s:
            row = s.get(HostResponse, (self.app_id, _key(url)))

            if row is None:
                return None

            return Cached(row.etag, row.last_modified, json.loads(row.body))

    def store(self, url: str, cached: Cached) -> None:
        with self.database.session() as s:
            row = s.get(HostResponse, (self.app_id, _key(url)))

            if row is None:
                row = HostResponse(app_id=self.app_id, key=_key(url))
                s.add(row)

            row.etag = cached.etag
            row.last_modified = cached.last_modified
            row.body = json.dumps(cached.body)
            row.stored_at = now()
            s.commit()


class QuotaMeter:
    """Keeps the freshest quota the answers reported and writes it once, when the work is done."""

    def __init__(self, database: Any, host_key: str) -> None:
        self.database = database
        self.host_key = host_key
        self.latest: Optional[Limit] = None

    def observe(self, limit: Limit) -> None:
        self.latest = limit

    def flush(self) -> None:
        if self.latest is None:
            return

        with self.database.session() as s:
            row = s.get(HostBudget, self.host_key)

            if row is None:
                row = HostBudget(host_key=self.host_key)
                s.add(row)

            row.remaining = self.latest.remaining
            row.quota = self.latest.limit
            row.reset_at = self.latest.reset_at
            row.observed_at = now()
            s.commit()

        self.latest = None


def blocked_until(database: Any, host_key: str, at: datetime) -> Optional[datetime]:
    """When the credential's quota comes back, if it is spent or nearly so right now."""
    with database.session() as s:
        row = s.get(HostBudget, host_key)

    if row is None or row.reset_at is None or row.reset_at <= at:
        return None

    if row.remaining is not None and row.remaining <= RESERVE:
        return row.reset_at

    return None


def host_key_of(organization_id: Optional[str], source_host_id: Optional[str]) -> str:
    return source_host_id or f"organization:{organization_id}"


def _key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()

"""The secret values an organization stored on the platform, opened, so a job's output can mask them verbatim."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from cryptography.exceptions import InvalidTag

from action_platform.core.exception import ActionPlatformError
from app.core.auth.crypto import Sealer
from app.core.db import DbSession
from app.core.db.database import Database
from app.repositories.integrations import (
    CiHostsReads,
    ConnectionsReads,
    HostsReads,
    PluginOptionStore,
)
from app.services.integrations.plugins.connections import PLATFORM
from app.services.integrations.plugins.options import decode, is_sealed, secret_keys

SHORTEST = 8
UNREADABLE = (ValueError, InvalidTag, ActionPlatformError)


def organization_secrets(
    database: Database, sealer: Sealer | None, organization_id: str
) -> frozenset[str]:
    """The secret plugin options of `organization_id` and of the platform, and the tokens of its code hosts, CI hosts and connected services; values shorter than `SHORTEST` are left out."""
    if sealer is None:
        return frozenset()

    found: set[str] = set()
    owners = {PLATFORM, organization_id or PLATFORM}

    with database.session() as s:
        for row in PluginOptionStore(s).of_organizations(owners):
            try:
                if is_sealed(row.value) or row.key in secret_keys(row.plugin):
                    found.update(_strings(decode(row.value, sealer)))
            except UNREADABLE:
                continue

        if organization_id:
            for sealed in _sealed_tokens(s, sealer, organization_id):
                try:
                    found.add(sealer.open(sealed).strip())
                except UNREADABLE:
                    continue

    return frozenset(v for v in found if len(v) >= SHORTEST)


def _sealed_tokens(s: DbSession, sealer: Sealer, organization_id: str) -> Iterator[str]:
    for host in HostsReads(s, sealer).hosts_of(organization_id):
        yield from filter(None, [host.token_encrypted, host.refresh_token_encrypted])

    for row in ConnectionsReads(s, sealer).connections_of(organization_id):
        yield from filter(None, [row.token_encrypted, row.refresh_token_encrypted])

    for ci in CiHostsReads(s, sealer).ci_hosts_of(organization_id):
        if ci.token_encrypted:
            yield ci.token_encrypted


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value.strip()
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)

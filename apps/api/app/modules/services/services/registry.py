"""The kinds of service an app can enable; each kind registers itself here, so this module never imports one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from app.core.errors import NotFound
from app.shared.db import DbSession

Guard = Callable[[DbSession, str], None]
Summary = Callable[[DbSession, str], dict[str, int]]


def _never(db: DbSession, app_id: str) -> None:
    return None


def _nothing(db: DbSession, app_id: str) -> dict[str, int]:
    return {}


@dataclass(frozen=True)
class DeployGrant:
    """What a kind hands one deploy of an app to a scope: `environment` for the deployed workload, never shown in a repr, and `reference`, the id of what was issued for it."""

    kind: str
    organization_id: str
    app_id: str
    scope: str
    reference: str
    environment: dict[str, str] = field(repr=False)


class DeployHook(Protocol):
    def grant(
        self, db: DbSession, organization_id: str, app_id: str, scope: str
    ) -> DeployGrant: ...

    def settle(self, db: DbSession, grant: DeployGrant) -> None: ...

    def discard(self, db: DbSession, grant: DeployGrant) -> None: ...


@dataclass(frozen=True)
class ServiceKind:
    """`providers` lists who may run it, the first being the default; `guard(db, app_id)` raises when the app cannot turn it off; `on_deploy`, when set, grants every deploy of an app that enabled it what its workload needs; `summary(db, app_id)` counts what the app keeps in it, shown only to callers holding `view_permission`."""

    kind: str
    name: str
    description: str
    providers: tuple[str, ...]
    guard: Guard = _never
    on_deploy: DeployHook | None = None
    summary: Summary = _nothing
    view_permission: str | None = None


KINDS: dict[str, ServiceKind] = {}


def register_kind(kind: ServiceKind) -> ServiceKind:
    KINDS[kind.kind] = kind

    return kind


def kinds() -> list[ServiceKind]:
    return sorted(KINDS.values(), key=lambda k: k.kind)


def kind_of(name: str) -> ServiceKind:
    if name not in KINDS:
        raise NotFound(f"no service {name!r} (services: {', '.join(sorted(KINDS))})")

    return KINDS[name]

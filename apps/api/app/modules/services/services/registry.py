"""The kinds of service an app can enable; each kind registers itself here, so this module never imports one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.core.errors import NotFound
from app.shared.db import DbSession

Guard = Callable[[DbSession, str], None]


def _never(db: DbSession, app_id: str) -> None:
    return None


@dataclass(frozen=True)
class ServiceKind:
    """`providers` lists who may run it, the first being the default; `guard(db, app_id)` raises when the app cannot turn it off."""

    kind: str
    name: str
    description: str
    providers: tuple[str, ...]
    guard: Guard = _never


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

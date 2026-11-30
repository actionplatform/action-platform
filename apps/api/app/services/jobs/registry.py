"""Which callable runs which job kind — filled by the contexts that own the kinds, read by the worker. A context registers at import, a module through its register_jobs(); the worker imports the contexts and the handler table calls the modules'."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

Handler = Callable[[dict[str, Any]], Any]
Factory = Callable[["JobServices"], Handler]


class JobServices:
    """What a handler factory receives: the database, the sealer, the registry of apps, the invitation sender."""

    def __init__(
        self, database: Any, sealer: Any, registry: Any, invites: Any = None
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.invites = invites


_factories: dict[str, Factory] = {}
_locks: dict[str, tuple[str, ...]] = {}


def register(kind: str, factory: Factory, locks: Iterable[str] = ()) -> None:
    """`locks` names what a job of `kind` holds while it runs: `workspace` (the app's clone), `protection`, `security`, `deploy` (the app and the job's scope)."""
    _factories[kind] = factory
    _locks[kind] = tuple(locks)


def locks_of(kind: str) -> tuple[str, ...]:
    return _locks.get(kind, ())


def kinds() -> list[str]:
    return sorted(_factories)


def handlers(services: JobServices) -> dict[str, Handler]:
    return {kind: factory(services) for kind, factory in _factories.items()}

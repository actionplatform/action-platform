"""The organization a plugin acts for. The hosted platform runs a job for one organization inside `acting_for`, and every options store a plugin holds then reads that organization's values; outside it, and on a machine, the store is the process's own."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from action_platform.abc.options import Credential, Options

_organization: ContextVar[str] = ContextVar("plugin_organization", default="")


def current_organization() -> str:
    """The id of the organization the running job acts for; empty outside one."""
    return _organization.get()


@contextmanager
def acting_for(organization_id: str) -> Iterator[None]:
    token = _organization.set(organization_id or "")

    try:
        yield
    finally:
        _organization.reset(token)


class ScopedOptions(Options):
    """The options store a plugin keeps from registration: every call resolves the store of the organization acting at that moment."""

    def __init__(self, slug: str, resolve: Callable[[str], Options]) -> None:
        self.slug = slug
        self.resolve = resolve

    def _store(self) -> Options:
        return self.resolve(self.slug)

    def get(self, key: str, default: Any = None) -> Any:
        return self._store().get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._store().set(key, value)

    def delete(self, key: str) -> None:
        self._store().delete(key)

    def all(self) -> dict[str, Any]:
        return self._store().all()

    def credential(self, kind: str) -> Credential | None:
        return self._store().credential(kind)


__all__ = ["ScopedOptions", "acting_for", "current_organization"]

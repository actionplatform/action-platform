"""A secret backend in memory for tests: values live in a class-level dict keyed by the connection's account, and `plug_memory_backend` makes it the only installed backend."""

from __future__ import annotations

import builtins
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest import mock

from action_platform.core.secrets import (
    BackendCheck,
    SecretBackend,
    SecretBackendError,
    SecretMetadata,
    SecretRef,
)

SLUG = "memory"


class MemorySecretBackend(SecretBackend):
    slug = SLUG
    name = "In memory"
    values: dict[tuple[str, str, str, str], str] = {}
    versions: dict[tuple[str, str, str, str], int] = {}
    refused: set[str] = set()

    @classmethod
    def reset(cls) -> None:
        cls.values.clear()
        cls.versions.clear()
        cls.refused.clear()

    def _key(self, ref: SecretRef) -> tuple[str, str, str, str]:
        return (self.settings.get("account", ""), ref.app, ref.scope, ref.name)

    def _guard(self, ref: SecretRef) -> None:
        if ref.scope in self.refused:
            raise SecretBackendError(f"the backend refused scope {ref.scope}")

    def put(self, ref: SecretRef, value: str) -> SecretMetadata:
        self._guard(ref)
        key = self._key(ref)
        self.values[key] = value
        self.versions[key] = self.versions.get(key, 0) + 1

        return SecretMetadata(ref, str(self.versions[key]), datetime.now(timezone.utc))

    def get(self, ref: SecretRef) -> str:
        self._guard(ref)

        if self._key(ref) not in self.values:
            raise SecretBackendError(f"no value for {ref.name} in {ref.scope}")

        return self.values[self._key(ref)]

    def delete(self, ref: SecretRef) -> None:
        self._guard(ref)
        self.values.pop(self._key(ref), None)
        self.versions.pop(self._key(ref), None)

    def list(self, app: str, scope: str) -> builtins.list[SecretMetadata]:
        return [
            SecretMetadata(SecretRef(a, s, n), str(self.versions[(o, a, s, n)]))
            for o, a, s, n in sorted(self.values)
            if o == self.settings.get("account", "") and a == app and s == scope
        ]

    def metadata(self, ref: SecretRef) -> SecretMetadata | None:
        version = self.versions.get(self._key(ref))

        return None if version is None else SecretMetadata(ref, str(version))

    def check(self) -> BackendCheck:
        return BackendCheck("connected", "kept in memory", [("write", True)])


@contextmanager
def plug_memory_backend() -> Iterator[type[MemorySecretBackend]]:
    MemorySecretBackend.reset()

    with (
        mock.patch(
            "action_platform.core.module.load_secret_backends",
            return_value={SLUG: MemorySecretBackend},
        ),
        mock.patch(
            "action_platform.core.secrets.discovery.builtin_backends",
            return_value={},
        ),
    ):
        yield MemorySecretBackend

    MemorySecretBackend.reset()

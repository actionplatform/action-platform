"""SecretBackend: the store a secret's value lives in. The core knows no provider: the package's providers ship the built-in ones and a plugin ships another under the `action_platform.secret_backend` entry-point group."""

from __future__ import annotations

import builtins
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import ClassVar, Literal

from action_platform.abc.plugin import Option
from action_platform.core.exception import ActionPlatformError

CheckStatus = Literal["connected", "unauthorized", "error"]
Identity = Callable[[str], str]


class SecretBackendError(ActionPlatformError):
    """The backend refused or could not be reached; the message never carries a value."""


@dataclass(frozen=True)
class SecretRef:
    """Where one value lives: the app, the scope it is applied to and its name."""

    app: str
    scope: str
    name: str


@dataclass(frozen=True)
class SecretMetadata:
    """What a backend says about a value without reading it."""

    ref: SecretRef
    version: str = ""
    updated_at: datetime | None = None


@dataclass(frozen=True)
class BackendCheck:
    """Whether a connection works: each step the backend ran and how it went."""

    status: CheckStatus
    detail: str = ""
    steps: list[tuple[str, bool]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "connected"


class SecretBackend(ABC):
    """Built from the organization's connection settings (account, region, role and the plugin's own options) and, where the platform signs one, `identity(audience)`: its OIDC token about the organization. `options` is the connect form the platform draws, `connect_template` the stack its connect command deploys."""

    slug: str
    name: str = ""
    options: ClassVar[tuple[Option, ...]] = ()
    connect_template: ClassVar[Path | None] = None

    def __init__(
        self, settings: Mapping[str, str], identity: Identity | None = None
    ) -> None:
        self.settings = dict(settings)
        self.identity = identity

    @abstractmethod
    def put(self, ref: SecretRef, value: str) -> SecretMetadata:
        """Write `value` at `ref`, replacing what was there."""

    @abstractmethod
    def get(self, ref: SecretRef) -> str:
        """The value at `ref`; `SecretBackendError` when there is none."""

    @abstractmethod
    def delete(self, ref: SecretRef) -> None:
        """Remove the value at `ref`; nothing there is not an error."""

    @abstractmethod
    def list(self, app: str, scope: str) -> builtins.list[SecretMetadata]:
        """The values kept for `app` in `scope`, without reading them."""

    @abstractmethod
    def metadata(self, ref: SecretRef) -> SecretMetadata | None:
        """What the backend knows about the value at `ref`; None when there is none."""

    def check(self) -> BackendCheck:
        """Whether the settings work; a backend with no check answers `error`."""
        return BackendCheck("error", "this backend has no connection check")

"""Secrets: the backend interface a plugin implements and how the core finds the installed ones."""

from action_platform.core.secrets.backend import (
    BackendCheck,
    Identity,
    SecretBackend,
    SecretBackendError,
    SecretMetadata,
    SecretRef,
)
from action_platform.core.secrets.discovery import (
    GROUP,
    backend_class,
    backends,
    packages,
)

__all__ = [
    "GROUP",
    "BackendCheck",
    "Identity",
    "SecretBackend",
    "SecretBackendError",
    "SecretMetadata",
    "SecretRef",
    "backend_class",
    "backends",
    "packages",
]

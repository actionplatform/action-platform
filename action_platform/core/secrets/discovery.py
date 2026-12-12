"""The secret backends installed plugins provide, by entry-point name."""

from __future__ import annotations

from action_platform.core import module
from action_platform.core.secrets.backend import SecretBackend, SecretBackendError

GROUP = "action_platform.secret_backend"


def backends() -> dict[str, type[SecretBackend]]:
    """Every installed backend that really is a `SecretBackend`, by its entry-point name."""
    return {
        slug: found
        for slug, found in module.load_secret_backends().items()
        if isinstance(found, type) and issubclass(found, SecretBackend)
    }


def backend_class(slug: str) -> type[SecretBackend]:
    found = backends()

    if slug not in found:
        names = ", ".join(sorted(found)) or "none"

        raise SecretBackendError(
            f"no secret backend {slug!r} is installed (installed: {names})"
        )

    return found[slug]


def packages() -> dict[str, str]:
    """The distribution that ships each backend, by entry-point name."""
    return module.provider_packages(GROUP)

"""The secret backends the package ships and those installed plugins provide, by slug."""

from __future__ import annotations

from action_platform.core import module, wiring
from action_platform.core.secrets.backend import SecretBackend, SecretBackendError

GROUP = "action_platform.secret_backend"
PACKAGE = "action-platform"


def builtin_backends() -> dict[str, type]:
    """The backends the composition root registered as built in."""
    return dict(wiring.builder("secret_backends")())


def backends() -> dict[str, type[SecretBackend]]:
    """Every backend that really is a `SecretBackend`: the built-in ones, then those plugins register under a slug not taken."""
    found = {**module.load_secret_backends(), **builtin_backends()}

    return {
        slug: cls
        for slug, cls in found.items()
        if isinstance(cls, type) and issubclass(cls, SecretBackend)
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
    """The distribution that ships each backend, by slug."""
    return {
        **module.provider_packages(GROUP),
        **{slug: PACKAGE for slug in builtin_backends()},
    }

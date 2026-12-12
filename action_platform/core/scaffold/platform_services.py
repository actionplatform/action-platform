"""Services the platform itself runs for an app: no template, only `<name> = "platform"` under [services] in platform.toml."""

from __future__ import annotations

from pathlib import Path

from action_platform.core.exception import TemplateError
from action_platform.core.manifest.manifest import Manifest

PROVIDER = "platform"
SERVICES = {"secrets": "Secrets kept by the platform, read at runtime through it"}


def is_platform_service(name: str) -> bool:
    return name in SERVICES


def enable_platform_service(
    project: Path, name: str, provider: str | None = None
) -> str:
    """Record `name = "platform"` under [services]; the provider, when given, must be `platform`."""
    if provider not in (None, PROVIDER):
        raise TemplateError(
            f"service {name} has no provider {provider!r} (available: {PROVIDER})"
        )

    Manifest.of(project).set_service(name, PROVIDER)

    return PROVIDER

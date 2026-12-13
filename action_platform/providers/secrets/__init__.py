"""Secret backends the package ships (none); a backend comes from the plugin that registers it in the `action_platform.secret_backend` entry-point group."""

from action_platform.core.secrets import SecretBackend

BUILTIN_SECRET_BACKENDS: dict[str, type[SecretBackend]] = {}

__all__ = ["BUILTIN_SECRET_BACKENDS"]

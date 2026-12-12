"""Secret backends the package ships; another comes from the plugin that registers it in the `action_platform.secret_backend` entry-point group."""

from action_platform.core.secrets import SecretBackend
from action_platform.providers.secrets.aws_ssm import SsmBackend

BUILTIN_SECRET_BACKENDS: dict[str, type[SecretBackend]] = {
    SsmBackend.slug: SsmBackend,
}

__all__ = ["BUILTIN_SECRET_BACKENDS", "SsmBackend"]

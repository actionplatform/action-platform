"""AI providers: the models a task can run on. xAI Grok is built in; another comes from the plugin that registers it in the `action_platform.ai_provider` entry-point group."""

from __future__ import annotations

from action_platform.abc.ai import AIProvider
from action_platform.core import module
from action_platform.core.exception import ConfigError
from action_platform.providers.ai.fake import FakeProvider
from action_platform.providers.ai.xai import GrokProvider
from action_platform.providers.registry import ProviderRegistry

AI_PROVIDERS: ProviderRegistry[AIProvider] = ProviderRegistry("ai provider")
AI_PROVIDERS.register(GrokProvider, "grok")

DEFAULT_AI_PROVIDER = GrokProvider.name


def ai_provider_classes() -> dict[str, type[AIProvider]]:
    """Every provider a setting may name: the built-in ones and those installed plugins register."""
    found: dict[str, type[AIProvider]] = {
        k: AI_PROVIDERS.classes[k] for k in AI_PROVIDERS.kinds()
    }

    for kind, cls in module.load_ai_providers().items():
        found.setdefault(kind, cls)

    return found


def ai_provider_kinds() -> tuple[str, ...]:
    return tuple(ai_provider_classes())


def build_ai_provider(
    kind: str,
    api_key: str = "",
    model: str = "",
    timeout: float = 120.0,
    retries: int = 2,
) -> AIProvider:
    kind = kind or DEFAULT_AI_PROVIDER
    args = {"api_key": api_key, "model": model, "timeout": timeout, "retries": retries}

    if kind in AI_PROVIDERS.classes:
        return AI_PROVIDERS.build(kind, **args)

    plugins = module.load_ai_providers()

    if kind not in plugins:
        raise ConfigError(
            f"unknown ai provider: {kind} (available: {', '.join(ai_provider_kinds())})"
        )

    registry: ProviderRegistry[AIProvider] = ProviderRegistry("ai provider")
    registry.classes[kind] = plugins[kind]

    return registry.build(kind, **args)


__all__ = [
    "AI_PROVIDERS",
    "DEFAULT_AI_PROVIDER",
    "FakeProvider",
    "GrokProvider",
    "ai_provider_classes",
    "ai_provider_kinds",
    "build_ai_provider",
]

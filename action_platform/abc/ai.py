"""AIProvider ABC: a model that answers one request with a value of a Pydantic schema."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar, Generic, Literal, TypeVar

from pydantic import BaseModel

from action_platform.core.exception import ProviderError

T = TypeVar("T", bound=BaseModel)

Effort = Literal["low", "medium", "high"]
Reason = Literal[
    "auth",
    "rate_limit",
    "timeout",
    "unavailable",
    "refused",
    "invalid_output",
    "too_large",
    "failed",
]


class AIProviderError(ProviderError):
    """A provider call that gave no usable value; `reason` says which kind, `retryable` whether trying again later can help."""

    def __init__(self, message: str, reason: Reason = "failed") -> None:
        super().__init__(message)
        self.reason: Reason = reason

    @property
    def retryable(self) -> bool:
        return self.reason in ("rate_limit", "timeout", "unavailable")


@dataclass(frozen=True)
class AIInput:
    """One piece of what the model reads: `ref` is the id an answer cites, `kind` what it is (file, commit, note)."""

    ref: str
    name: str
    kind: str
    content: str


@dataclass(frozen=True)
class AIRequest:
    system: str
    inputs: list[AIInput]
    max_output: int = 8000
    effort: Effort = "medium"
    feedback: str = ""


@dataclass(frozen=True)
class AIUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens

    def __add__(self, other: AIUsage) -> AIUsage:
        return AIUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
        )


@dataclass(frozen=True)
class AIResult(Generic[T]):
    value: T
    provider: str
    model: str
    usage: AIUsage = field(default_factory=AIUsage)
    prompt_version: str = ""


class AIProvider(ABC):
    """A model behind an API. `name` is the kind platform settings pick it by, `models` the ids it documents, `default_model` the one used when none is set."""

    name: ClassVar[str]
    models: ClassVar[tuple[str, ...]] = ()
    default_model: ClassVar[str] = ""

    def __init__(
        self,
        api_key: str = "",
        model: str = "",
        timeout: float = 120.0,
        retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.model = model or self.default_model
        self.timeout = timeout
        self.retries = retries

    @abstractmethod
    def generate(self, request: AIRequest, schema: type[T]) -> AIResult[T]:
        """One answer to `request` as a `schema` instance; raises AIProviderError when there is none."""


__all__ = [
    "AIInput",
    "AIProvider",
    "AIProviderError",
    "AIRequest",
    "AIResult",
    "AIUsage",
    "Effort",
    "Reason",
]

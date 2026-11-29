"""FakeProvider: answers from a queue, for tests and local runs without a model; records every request it was sent."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any, ClassVar

from pydantic import BaseModel, ValidationError

from action_platform.abc.ai import (
    AIMessage,
    AIProvider,
    AIProviderError,
    AIRequest,
    AIResult,
    AIStep,
    AITool,
    AIToolCall,
    AIUsage,
    Effort,
    T,
)

Answer = BaseModel | dict[str, Any] | str | Exception | Callable[[AIRequest], Any]
Scripted = AIStep | Exception | Callable[[Sequence[AIMessage]], AIStep]


class FakeProvider(AIProvider):
    name: ClassVar[str] = "fake"
    models: ClassVar[tuple[str, ...]] = ("fake-1",)
    default_model: ClassVar[str] = "fake-1"

    def __init__(
        self,
        api_key: str = "",
        model: str = "",
        timeout: float = 120.0,
        retries: int = 2,
        answers: list[Answer] | None = None,
        usage: AIUsage | None = None,
        steps: list[Scripted] | None = None,
    ) -> None:
        super().__init__(api_key, model, timeout, retries)
        self.answers: list[Answer] = list(answers or [])
        self.requests: list[AIRequest] = []
        self.usage = usage or AIUsage(100, 50)
        self.steps: list[Scripted] = list(steps or [])
        self.conversations: list[list[AIMessage]] = []
        self.tools: list[list[AITool]] = []
        self.called = 0

    def call(self, name: str, text: str = "", **arguments: Any) -> AIStep:
        """A scripted turn that calls `name` with `arguments`."""
        self.called += 1
        call = AIToolCall(f"call-{self.called}", name, json.dumps(arguments))

        return AIStep(text, (call,), self.name, self.model, self.usage, "tool_calls")

    def say(self, text: str) -> AIStep:
        return AIStep(text, (), self.name, self.model, self.usage, "stop")

    def step(
        self,
        conversation: Sequence[AIMessage],
        tools: Sequence[AITool],
        max_output: int = 4000,
        effort: Effort = "medium",
    ) -> AIStep:
        self.conversations.append(list(conversation))
        self.tools.append(list(tools))

        if not self.steps:
            raise AIProviderError("the fake provider has no step left", "failed")

        scripted = self.steps.pop(0)

        if isinstance(scripted, Exception):
            raise scripted

        return scripted if isinstance(scripted, AIStep) else scripted(conversation)

    def generate(self, request: AIRequest, schema: type[T]) -> AIResult[T]:
        self.requests.append(request)

        if not self.answers:
            raise AIProviderError("the fake provider has no answer left", "failed")

        answer = self.answers.pop(0)

        if callable(answer) and not isinstance(answer, type):
            answer = answer(request)

        if isinstance(answer, Exception):
            raise answer

        if isinstance(answer, str) and not answer.strip():
            raise AIProviderError("the model gave no answer", "refused")

        try:
            if isinstance(answer, BaseModel):
                value = schema.model_validate(answer.model_dump())
            elif isinstance(answer, str):
                value = schema.model_validate_json(answer)
            else:
                value = schema.model_validate(answer)
        except ValidationError as e:
            raise AIProviderError(
                f"the answer does not match {schema.__name__}", "invalid_output"
            ) from e

        return AIResult(
            value=value, provider=self.name, model=self.model, usage=self.usage
        )


__all__ = ["FakeProvider"]

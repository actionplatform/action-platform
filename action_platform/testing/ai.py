"""The contract every AI provider passes. A provider's test subclasses `AIProviderContract` and builds the provider over a transport it controls."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from action_platform.abc.ai import (
    AIInput,
    AIProvider,
    AIProviderError,
    AIRequest,
    AIResult,
    Reason,
)


class Answer(BaseModel):
    summary: str
    items: list[str]


REQUEST = AIRequest(
    system="Summarize the inputs.",
    inputs=[AIInput(ref="a", name="README.md", kind="file", content="hello")],
    max_output=500,
)


class AIProviderContract:
    def make(self, answers: list[str]) -> AIProvider:
        """A provider whose model answers each call with the next raw text of `answers`."""
        raise NotImplementedError

    def failing(self, reason: Reason) -> AIProvider:
        """A provider whose transport fails every call the way `reason` names."""
        raise NotImplementedError

    def test_answers_with_an_instance_of_the_schema(self) -> None:
        result = self.make(['{"summary": "hi", "items": ["a"]}']).generate(
            REQUEST, Answer
        )

        assert isinstance(result, AIResult)
        assert result.value == Answer(summary="hi", items=["a"])
        assert result.provider
        assert result.model
        assert result.usage.total >= 0

    def test_names_its_kind_and_a_default_model(self) -> None:
        provider = self.make([])

        assert provider.name
        assert provider.model
        assert not provider.models or provider.default_model in provider.models

    def test_an_answer_off_the_schema_is_invalid_output(self) -> None:
        with pytest.raises(AIProviderError) as raised:
            self.make(['{"summary": 3}']).generate(REQUEST, Answer)

        assert raised.value.reason == "invalid_output"

    def test_an_empty_answer_is_a_refusal(self) -> None:
        with pytest.raises(AIProviderError) as raised:
            self.make([""]).generate(REQUEST, Answer)

        assert raised.value.reason == "refused"

    @pytest.mark.parametrize("reason", ["auth", "rate_limit", "timeout", "unavailable"])
    def test_a_transport_failure_is_typed(self, reason: Reason) -> None:
        with pytest.raises(AIProviderError) as raised:
            self.failing(reason).generate(REQUEST, Answer)

        assert raised.value.reason == reason
        assert raised.value.retryable == (reason != "auth")


__all__ = ["REQUEST", "AIProviderContract", "Answer"]

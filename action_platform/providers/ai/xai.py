"""xAI Grok through the official `xai-sdk`: one chat per request, the answer constrained to the schema's JSON schema."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any, ClassVar

from pydantic import ValidationError

from action_platform.abc.ai import (
    AIInput,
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
    Reason,
    T,
)

EFFORT_MODELS = ("grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3")
STATUS: dict[str, Reason] = {
    "UNAUTHENTICATED": "auth",
    "PERMISSION_DENIED": "auth",
    "RESOURCE_EXHAUSTED": "rate_limit",
    "DEADLINE_EXCEEDED": "timeout",
    "UNAVAILABLE": "unavailable",
    "INTERNAL": "unavailable",
    "INVALID_ARGUMENT": "failed",
    "NOT_FOUND": "failed",
    "FAILED_PRECONDITION": "failed",
}
TRUNCATED = ("REASON_MAX_LEN", "REASON_MAX_CONTEXT", "REASON_TIME_LIMIT")


def render(item: AIInput) -> str:
    return f'<input ref="{item.ref}" name="{item.name}" kind="{item.kind}">\n{item.content}\n</input>'


def sdk() -> Any:
    try:
        import xai_sdk
    except ImportError as e:
        raise AIProviderError(
            "the xAI SDK is not installed: pip install 'action-platform[ai]'",
            "unavailable",
        ) from e

    return xai_sdk


def sdk_chat() -> Any:
    sdk()
    import xai_sdk.chat

    return xai_sdk.chat


def sdk_proto() -> Any:
    sdk()
    from xai_sdk.proto import chat_pb2

    return chat_pb2


def to_messages(conversation: Sequence[AIMessage]) -> list[Any]:
    """`conversation` as xAI chat messages: an assistant turn keeps its tool calls, a tool result its call id."""
    chat_roles = sdk_chat()
    proto = sdk_proto()
    out: list[Any] = []

    for message in conversation:
        if message.role == "system":
            out.append(chat_roles.system(message.content))
        elif message.role == "user":
            out.append(chat_roles.user(message.content))
        elif message.role == "tool":
            out.append(chat_roles.tool_result(message.content, message.tool_call_id))
        else:
            turn = (
                chat_roles.assistant(message.content)
                if message.content
                else proto.Message(role=proto.MessageRole.ROLE_ASSISTANT)
            )
            turn.tool_calls.extend(
                proto.ToolCall(
                    id=c.id,
                    type=proto.ToolCallType.TOOL_CALL_TYPE_CLIENT_SIDE_TOOL,
                    function=proto.FunctionCall(name=c.name, arguments=c.arguments),
                )
                for c in message.tool_calls
            )
            out.append(turn)

    return out


def calls_of(response: Any) -> tuple[AIToolCall, ...]:
    """The client-side calls of a response; xAI runs its own server-side tools and the platform declares none."""
    proto = sdk_proto()
    client = (
        proto.ToolCallType.TOOL_CALL_TYPE_INVALID,
        proto.ToolCallType.TOOL_CALL_TYPE_CLIENT_SIDE_TOOL,
    )

    return tuple(
        AIToolCall(str(c.id), str(c.function.name), str(c.function.arguments or "{}"))
        for c in getattr(response, "tool_calls", None) or ()
        if getattr(c, "type", 0) in client
    )


def reason_of(error: Exception) -> tuple[Reason, str]:
    code = getattr(error, "code", None)
    status = getattr(code() if callable(code) else code, "name", "") or ""
    details = getattr(error, "details", None)
    message = (
        (details() if callable(details) else details)
        or str(error)
        or type(error).__name__
    )

    return STATUS.get(status, "failed"), f"{status or type(error).__name__}: {message}"


class GrokProvider(AIProvider):
    name: ClassVar[str] = "xai"
    models: ClassVar[tuple[str, ...]] = ("grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3")
    default_model: ClassVar[str] = "grok-4.7"

    def __init__(
        self,
        api_key: str = "",
        model: str = "",
        timeout: float = 120.0,
        retries: int = 2,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(api_key, model, timeout, retries)
        self._client = client
        self.sleep = sleep

    @property
    def client(self) -> Any:
        if self._client is None:
            if not self.api_key:
                raise AIProviderError("no xAI API key", "auth")

            self._client = sdk().Client(api_key=self.api_key, timeout=self.timeout)

        return self._client

    def generate(self, request: AIRequest, schema: type[T]) -> AIResult[T]:
        for attempt in range(self.retries + 1):
            try:
                return self._once(request, schema)
            except AIProviderError as e:
                if not e.retryable or attempt == self.retries:
                    raise

                self.sleep(min(2.0**attempt, 20.0))

        raise AIProviderError("no answer", "failed")

    def step(
        self,
        conversation: Sequence[AIMessage],
        tools: Sequence[AITool],
        max_output: int = 4000,
        effort: Effort = "medium",
    ) -> AIStep:
        for attempt in range(self.retries + 1):
            try:
                return self._turn(conversation, tools, max_output, effort)
            except AIProviderError as e:
                if not e.retryable or attempt == self.retries:
                    raise

                self.sleep(min(2.0**attempt, 20.0))

        raise AIProviderError("no answer", "failed")

    def _turn(
        self,
        conversation: Sequence[AIMessage],
        tools: Sequence[AITool],
        max_output: int,
        effort: Effort,
    ) -> AIStep:
        chat_roles = sdk_chat()
        options: dict[str, Any] = {"max_tokens": max_output}

        if tools:
            options["tools"] = [
                chat_roles.tool(t.name, t.description, t.parameters) for t in tools
            ]
            options["tool_choice"] = "auto"

        if self.model.startswith(EFFORT_MODELS):
            options["reasoning_effort"] = effort

        try:
            chat = self.client.chat.create(
                model=self.model, messages=to_messages(conversation), **options
            )
            response = chat.sample()
        except AIProviderError:
            raise
        except Exception as e:
            reason, message = reason_of(e)
            raise AIProviderError(f"xAI refused the request: {message}", reason) from e

        text = getattr(response, "content", "") or ""
        calls = calls_of(response)
        finish = str(getattr(response, "finish_reason", "") or "")

        if not calls and not text.strip():
            if finish in TRUNCATED:
                raise AIProviderError(f"the turn was cut short ({finish})", "too_large")

            raise AIProviderError("the model gave no answer", "refused")

        return AIStep(text, calls, self.name, self.model, self._usage(response), finish)

    def _once(self, request: AIRequest, schema: type[T]) -> AIResult[T]:
        chat_roles = sdk_chat()
        options: dict[str, Any] = {
            "max_tokens": request.max_output,
            "response_format": schema,
        }

        if self.model.startswith(EFFORT_MODELS):
            options["reasoning_effort"] = request.effort

        messages = [
            chat_roles.system(request.system),
            chat_roles.user("\n\n".join(render(i) for i in request.inputs)),
        ]

        if request.feedback:
            messages.append(chat_roles.user(request.feedback))

        try:
            chat = self.client.chat.create(
                model=self.model, messages=messages, **options
            )
            response = chat.sample()
        except AIProviderError:
            raise
        except Exception as e:
            reason, message = reason_of(e)
            raise AIProviderError(f"xAI refused the request: {message}", reason) from e

        return AIResult(
            value=self._parse(response, schema),
            provider=self.name,
            model=self.model,
            usage=self._usage(response),
        )

    @staticmethod
    def _parse(response: Any, schema: type[T]) -> T:
        content = getattr(response, "content", "") or ""
        finish = str(getattr(response, "finish_reason", "") or "")

        if not content.strip():
            raise AIProviderError("the model gave no answer", "refused")

        if finish in TRUNCATED:
            raise AIProviderError(f"the answer was cut short ({finish})", "too_large")

        try:
            return schema.model_validate_json(content)
        except ValidationError as e:
            raise AIProviderError(
                f"the answer does not match {schema.__name__}: {e.error_count()} error(s)",
                "invalid_output",
            ) from e

    @staticmethod
    def _usage(response: Any) -> AIUsage:
        usage = getattr(response, "usage", None)

        return AIUsage(
            int(getattr(usage, "prompt_tokens", 0) or 0),
            int(getattr(usage, "completion_tokens", 0) or 0)
            + int(getattr(usage, "reasoning_tokens", 0) or 0),
        )


__all__ = ["GrokProvider"]

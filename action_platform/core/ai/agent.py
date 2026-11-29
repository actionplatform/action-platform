"""AIAgent: a model works through a conversation, calling allowlisted tools, until it finishes, the budget runs out or the caller stops it."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from action_platform.abc.ai import (
    AIMessage,
    AIProvider,
    AIProviderError,
    AIStep,
    AIUsage,
    Effort,
)
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.task import prompt_text
from action_platform.core.ai.tools import FINISH, Toolset

log = logging.getLogger("action_platform.ai")

Status = Literal["finished", "budget", "failed", "cancelled"]
NUDGE = "Continue with the tools. When the work is done, or cannot be done, call `finish` with a summary."
RESULT_CHARS = 20_000
FIX_PROMPT = ("fix", "v1")
CI_FIX_PROMPT = ("fix_ci", "v1")


@dataclass(frozen=True)
class Budget:
    """When the agent stops on its own: after `steps` model turns, `tokens` tokens or `seconds` of wall time."""

    steps: int = 40
    tokens: int = 600_000
    seconds: float = 1800.0
    max_output: int = 8000
    effort: Effort = "medium"

    def as_dict(self) -> dict[str, Any]:
        return {"steps": self.steps, "tokens": self.tokens, "seconds": self.seconds}


@dataclass(frozen=True)
class Entry:
    """One line of the transcript: a model turn, or a tool's answer to one of its calls."""

    role: str
    content: str
    at: float
    tool: str = ""
    arguments: str = ""
    call_id: str = ""
    ok: bool = True
    tokens: int = 0

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "role": self.role,
            "content": self.content,
            "at": round(self.at, 2),
        }

        if self.tool:
            out |= {"tool": self.tool, "arguments": self.arguments, "ok": self.ok}

        if self.call_id:
            out["call_id"] = self.call_id

        if self.tokens:
            out["tokens"] = self.tokens

        return out


@dataclass
class AgentOutcome:
    status: Status
    reason: str
    summary: str
    steps: int
    usage: AIUsage
    provider: str
    model: str
    seconds: float
    transcript: list[Entry] = field(default_factory=list)

    @property
    def finished(self) -> bool:
        return self.status == "finished"

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "reason": self.reason,
            "summary": self.summary,
            "steps": self.steps,
            "usage": {
                "input_tokens": self.usage.input_tokens,
                "output_tokens": self.usage.output_tokens,
            },
            "provider": self.provider,
            "model": self.model,
            "seconds": round(self.seconds, 1),
        }


def clip(text: str, limit: int = RESULT_CHARS) -> str:
    if len(text) <= limit:
        return text

    return (
        text[: limit // 2]
        + f"\n[... {len(text) - limit} characters cut ...]\n"
        + text[-limit // 2 :]
    )


def fix_prompt() -> str:
    """The system prompt of an agent that fixes a repository through the fix toolset."""
    return prompt_text(*FIX_PROMPT)


def ci_fix_prompt() -> str:
    """The system prompt of an agent that fixes a repository through the staged toolset, tested by the app's CI."""
    return prompt_text(*CI_FIX_PROMPT)


class AIAgent:
    """`should_stop` is asked before every turn (a cancelled job); `on_event` hears one line per turn and per tool call, for live logs."""

    def __init__(
        self,
        provider: AIProvider,
        tools: Toolset,
        budget: Budget | None = None,
        masker: SecretMasker | None = None,
        should_stop: Callable[[], bool] = lambda: False,
        on_event: Callable[[str], None] = log.info,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.provider = provider
        self.tools = tools
        self.budget = budget or Budget()
        self.masker = masker or SecretMasker()
        self.should_stop = should_stop
        self.on_event = on_event
        self.clock = clock

    def run(self, system: str, brief: str) -> AgentOutcome:
        started = self.clock()
        conversation = [
            AIMessage("system", self.masker.redact(system)),
            AIMessage("user", self.masker.redact(brief)),
        ]
        transcript = [Entry("user", conversation[1].content, 0.0)]
        usage = AIUsage()
        steps = 0
        nudged = False
        specs = self.tools.specs()

        def done(status: Status, reason: str, summary: str = "") -> AgentOutcome:
            seconds = self.clock() - started
            log.info(
                "ai agent: %s via %s/%s, %d step(s), %d tokens, %.1fs",
                status,
                self.provider.name,
                self.provider.model,
                steps,
                usage.total,
                seconds,
            )

            return AgentOutcome(
                status,
                reason,
                summary,
                steps,
                usage,
                self.provider.name,
                self.provider.model,
                seconds,
                transcript,
            )

        while True:
            if self.should_stop():
                return done("cancelled", "stopped before the next turn")

            if steps >= self.budget.steps:
                return done(
                    "budget", f"the budget of {self.budget.steps} turns is spent"
                )

            if usage.total >= self.budget.tokens:
                return done(
                    "budget", f"the budget of {self.budget.tokens} tokens is spent"
                )

            if self.clock() - started >= self.budget.seconds:
                return done(
                    "budget",
                    f"the budget of {int(self.budget.seconds)} seconds is spent",
                )

            try:
                turn = self.provider.step(
                    conversation, specs, self.budget.max_output, self.budget.effort
                )
            except AIProviderError as e:
                return done("failed", f"{e.reason}: {e}")

            steps += 1
            usage = usage + turn.usage
            conversation.append(turn.message())
            transcript.append(self._said(turn, self.clock() - started))

            if turn.text.strip():
                self.on_event(f"agent: {turn.text.strip().splitlines()[0][:200]}")

            if not turn.tool_calls:
                if nudged:
                    return done(
                        "finished", "the model stopped calling tools", turn.text.strip()
                    )

                nudged = True
                conversation.append(AIMessage("user", NUDGE))
                continue

            nudged = False
            summary: str | None = None

            for call in turn.tool_calls:
                result = self.tools.call(call.name, call.arguments)
                self.on_event(f"{call.name}: {result.headline}")
                text = clip(self.masker.redact(result.text))
                conversation.append(AIMessage("tool", text, tool_call_id=call.id))
                transcript.append(
                    Entry(
                        "tool",
                        text,
                        self.clock() - started,
                        tool=call.name,
                        arguments=self.masker.redact(call.arguments),
                        call_id=call.id,
                        ok=result.ok,
                    )
                )

                if call.name == FINISH and result.ok:
                    summary = result.text

            if summary is not None:
                return done("finished", "the model called finish", summary)

    def _said(self, turn: AIStep, at: float) -> Entry:
        calls = ", ".join(c.name for c in turn.tool_calls)

        return Entry(
            "assistant",
            self.masker.redact(turn.text),
            at,
            arguments=calls,
            tokens=turn.usage.total,
        )


__all__ = [
    "CI_FIX_PROMPT",
    "FIX_PROMPT",
    "AIAgent",
    "AgentOutcome",
    "Budget",
    "Entry",
    "Status",
    "ci_fix_prompt",
    "clip",
    "fix_prompt",
]

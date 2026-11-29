"""AIRunner: one task on one source — collect, mask, fit the budget, ask the provider, check the answer, ask once more with what the check refused."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field, replace
from typing import Any, Generic, cast

from action_platform.abc.ai import (
    AIInput,
    AIProvider,
    AIProviderError,
    AIRequest,
    AIResult,
    AIUsage,
)
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.task import AITask, Dropped, Out, Source, Validated

log = logging.getLogger("action_platform.ai")

BUDGET = 200_000
MIN_SLICE = 500


@dataclass(frozen=True)
class Prepared:
    """What would be sent: the masked inputs within the budget, the files left out, the notices the model reads about them, and their digest."""

    inputs: list[AIInput]
    skipped: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    digest: str = ""


@dataclass(frozen=True)
class TaskOutcome(Generic[Out]):
    task: str
    value: Out
    dropped: list[Dropped]
    evidence: list[str]
    usage: AIUsage
    provider: str
    model: str
    prompt_version: str
    digest: str
    attempts: int = 1
    skipped: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "value": self.value.model_dump(mode="json"),
            "dropped": [d.as_dict() for d in self.dropped],
            "evidence": list(self.evidence),
            "usage": {
                "input_tokens": self.usage.input_tokens,
                "output_tokens": self.usage.output_tokens,
            },
            "provider": self.provider,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "digest": self.digest,
            "attempts": self.attempts,
            "skipped": list(self.skipped),
            "notices": list(self.notices),
        }


def digest_of(task: AITask[Any, Any], inputs: list[AIInput]) -> str:
    body = json.dumps(
        {
            "task": task.name,
            "prompt_version": task.prompt_version,
            "inputs": [[i.ref, i.name, i.kind, i.content] for i in inputs],
        },
        sort_keys=True,
        ensure_ascii=False,
    )

    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def feedback_of(dropped: list[Dropped]) -> str:
    lines = "\n".join(f"- {d.field}: {d.reason}" for d in dropped)

    return (
        "The platform checked your previous answer and refused these parts:\n"
        f"{lines}\n"
        "Answer again with the same schema. Keep what was accepted, fix or leave out what was refused, and never invent values the inputs do not support."
    )


class AIRunner:
    def __init__(
        self, masker: SecretMasker | None = None, budget: int = BUDGET
    ) -> None:
        self.masker = masker or SecretMasker()
        self.budget = budget

    def prepare(self, task: AITask[Source, Out], source: Source) -> Prepared:
        masked = self.masker.mask(task.collect(source))
        inputs, notices = self._fit(masked.inputs)
        notices = [
            *(f"{n} was not sent: it may hold secrets" for n in masked.skipped),
            *notices,
        ]

        if notices:
            inputs.append(
                AIInput(
                    ref="notice",
                    name="notice",
                    kind="notice",
                    content="\n".join(notices),
                )
            )

        return Prepared(inputs, masked.skipped, notices, digest_of(task, inputs))

    def _fit(self, inputs: list[AIInput]) -> tuple[list[AIInput], list[str]]:
        left = self.budget
        kept: list[AIInput] = []
        notices: list[str] = []

        for item in inputs:
            size = len(item.content)

            if size <= left:
                kept.append(item)
                left -= size
            elif left >= MIN_SLICE:
                kept.append(replace(item, content=item.content[:left] + "\n[trimmed]"))
                notices.append(
                    f"{item.name} was trimmed to {left} of {size} characters"
                )
                left = 0
            else:
                notices.append(f"{item.name} was left out: the input budget is spent")

        return kept, notices

    def run(
        self,
        task: AITask[Source, Out],
        source: Source,
        provider: AIProvider,
        prepared: Prepared | None = None,
    ) -> TaskOutcome[Out]:
        prepared = prepared or self.prepare(task, source)
        request = AIRequest(
            system=task.system_prompt(),
            inputs=prepared.inputs,
            max_output=task.max_output,
            effort=task.effort,
        )
        started = time.monotonic()
        usage = AIUsage()
        best: tuple[Validated[Out], AIResult[Any]] | None = None
        attempts = 0

        for attempt in (1, 2):
            attempts = attempt

            try:
                result = provider.generate(request, task.schema)
            except AIProviderError as e:
                if best is not None:
                    break

                if e.reason != "invalid_output" or attempt == 2:
                    self._audit(task, provider, attempts, usage, started, e.reason)
                    raise

                request = replace(
                    request,
                    feedback=f"Your previous answer did not match the schema: {e}. Answer again with the same schema.",
                )
                continue

            usage = usage + result.usage
            checked = task.validate(cast(Out, result.value), source)

            if best is None or len(checked.dropped) <= len(best[0].dropped):
                best = (checked, result)

            if not checked.dropped:
                break

            request = replace(request, feedback=feedback_of(checked.dropped))

        assert best is not None
        checked, result = best
        self._audit(
            task, provider, attempts, usage, started, "ok", len(checked.dropped)
        )

        return TaskOutcome(
            task=task.name,
            value=checked.value,
            dropped=checked.dropped,
            evidence=[i.ref for i in prepared.inputs if i.kind != "notice"],
            usage=usage,
            provider=result.provider,
            model=result.model,
            prompt_version=task.prompt_version,
            digest=prepared.digest,
            attempts=attempts,
            skipped=prepared.skipped,
            notices=prepared.notices,
        )

    @staticmethod
    def _audit(
        task: AITask[Any, Any],
        provider: AIProvider,
        attempts: int,
        usage: AIUsage,
        started: float,
        outcome: str,
        dropped: int = 0,
    ) -> None:
        log.info(
            "ai %s: %s via %s/%s, %d attempt(s), %d tokens, %d dropped, %.1fs",
            task.name,
            outcome,
            provider.name,
            provider.model,
            attempts,
            usage.total,
            dropped,
            time.monotonic() - started,
        )


__all__ = ["AIRunner", "Prepared", "TaskOutcome", "digest_of", "feedback_of"]

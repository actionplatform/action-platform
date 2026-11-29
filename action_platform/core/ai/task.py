"""AITask: one reusable AI feature — what it reads from a source, the prompt it sends, the schema it expects and the deterministic check its answer passes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from importlib import resources
from typing import ClassVar, Generic, TypeVar

from pydantic import BaseModel

from action_platform.abc.ai import AIInput, Effort
from action_platform.abc.repo_view import RepoView

Out = TypeVar("Out", bound=BaseModel)
Source = TypeVar("Source")

PROMPTS = "action_platform.core.ai.prompts"


@dataclass(frozen=True)
class Dropped:
    """A part of an answer the check refused: `field` is where it was, `reason` why."""

    field: str
    reason: str

    def as_dict(self) -> dict[str, str]:
        return {"field": self.field, "reason": self.reason}


@dataclass(frozen=True)
class Validated(Generic[Out]):
    value: Out
    dropped: list[Dropped] = field(default_factory=list)


def prompt_text(task: str, version: str) -> str:
    """The system prompt stored at `prompts/<task>/<version>.md`."""
    return (
        resources.files(PROMPTS)
        .joinpath(task)
        .joinpath(f"{version}.md")
        .read_text(encoding="utf-8")
    )


class AITask(ABC, Generic[Source, Out]):
    """`name` is the id results and settings refer to; `prompt_version` names the prompt file and is stored with every result."""

    name: ClassVar[str]
    schema: ClassVar[type[BaseModel]]
    prompt_version: ClassVar[str] = "v1"
    effort: ClassVar[Effort] = "medium"
    max_output: ClassVar[int] = 8000
    max_file_chars: ClassVar[int] = 20_000

    def system_prompt(self) -> str:
        return prompt_text(self.name, self.prompt_version)

    @abstractmethod
    def collect(self, source: Source) -> list[AIInput]:
        """The inputs the model reads from `source`: allowlisted paths only, each capped at `max_file_chars`."""

    @abstractmethod
    def validate(self, out: Out, source: Source) -> Validated[Out]:
        """`out` with every part the platform cannot accept removed, each named in `dropped`; never calls a model."""

    def file(self, view: RepoView, path: str, ref: str | None = None) -> AIInput | None:
        text = view.read_text(path)

        if text is None:
            return None

        if len(text) > self.max_file_chars:
            text = text[: self.max_file_chars] + "\n[truncated]"

        return AIInput(ref=ref or path, name=path, kind="file", content=text)


__all__ = ["AITask", "Dropped", "Out", "Source", "Validated", "prompt_text"]

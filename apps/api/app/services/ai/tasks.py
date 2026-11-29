"""Which AI tasks the platform runs: per task, what builds it, the permission to start it and how its source is made from the app's files."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from action_platform.abc.repo_view import RepoView
from action_platform.core.ai import AITask
from app.core.db.models import App, Organization
from app.core.errors import NotFound


@dataclass(frozen=True)
class AiSource:
    """What a task's source is made from: the organization, the app, the caller's params and the app's files at the head of its branch, read through the code host."""

    organization: Organization
    app: App
    params: dict[str, Any]
    files: RepoView


@dataclass(frozen=True)
class TaskSpec:
    name: str
    permission: str
    build: Callable[[], AITask[Any, Any]]
    source: Callable[[AiSource], Any] = field(default=lambda s: s)


_specs: dict[str, TaskSpec] = {}


def register_task(spec: TaskSpec) -> TaskSpec:
    _specs[spec.name] = spec

    return spec


def unregister_task(name: str) -> None:
    _specs.pop(name, None)


def task_spec(name: str) -> TaskSpec:
    spec = _specs.get(name)

    if spec is None:
        raise NotFound(
            f"no AI task {name} (available: {', '.join(sorted(_specs)) or 'none'})"
        )

    return spec


def task_names() -> list[str]:
    return sorted(_specs)

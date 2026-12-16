"""What a task listing is narrowed to."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TaskFilter:
    project_id: str | None = None
    status: str | None = None
    source: str | None = None

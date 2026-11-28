"""Which platform app a local checkout is."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class CurrentContext(BaseModel):
    directory: str
    remote: str | None = None
    branch: str | None = None
    organization: dict[str, Any] | None = None
    project: dict[str, Any] | None = None
    app: dict[str, Any] | None = None
    role: str | None = None
    scope: list[str] | None = None
    can: dict[str, bool] | None = None
    hint: str | None = None

"""An app's platform.toml and the commits that change it."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from action_platform.remote.schemas.base import Open


class ManifestText(BaseModel):
    content: str
    mirrored: bool | None = None
    file: str | None = None
    omitted: list[str] = []


class ConfigurationChanged(Open):
    installed: list[str] | None = None


class Committed(Open):
    sha: str
    branch: str
    pushed: bool
    pull_request: dict[str, Any] | None = None


class Initialized(Open):
    id: str
    registry_id: str
    name: str
    pushed: bool

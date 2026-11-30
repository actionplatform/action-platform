"""App › Settings › Runtime: the language runtime the app runs on, what each deploy target accepts, and a change of it."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.change_runs import ChangeMode
from app.schemas.projects import ReadinessCheck

RuntimeState = Literal["unset", "ok", "unsupported", "mismatch", "deprecating"]


class RuntimeOption(BaseModel):
    id: str
    language: str
    label: str
    deprecates: str | None = None


class RuntimeTarget(BaseModel):
    name: str
    kind: str
    supported: list[RuntimeOption] | None = None
    status: RuntimeState
    checks: list[ReadinessCheck]


class RuntimeView(BaseModel):
    language: str
    configured: str | None = None
    declared: str | None = None
    status: RuntimeState
    options: list[RuntimeOption] | None = None
    targets: list[RuntimeTarget]
    guarded_targets: list[str]


class RuntimeChange(BaseModel):
    runtime: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9.\-]*$")
    mode: ChangeMode | None = None

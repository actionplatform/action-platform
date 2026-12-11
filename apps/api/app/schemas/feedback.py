from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    kind: Literal["bug", "friction", "idea"]
    title: str = Field(min_length=5, max_length=120)
    what_happened: str = Field(min_length=10, max_length=4000)
    expected: str = Field(default="", max_length=2000)
    tool: str = Field(default="", max_length=120)
    steps: str = Field(default="", max_length=4000)


class FeedbackResult(BaseModel):
    number: int
    url: str
    duplicate: bool

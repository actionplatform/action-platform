"""The issue a feedback report became on the platform's repository."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open


class FeedbackSent(Open):
    number: int
    url: str
    duplicate: bool = False

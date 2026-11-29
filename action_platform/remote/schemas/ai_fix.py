"""Fix with AI: the job a start answers with."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open


class AiFixQueued(Open):
    job_id: str

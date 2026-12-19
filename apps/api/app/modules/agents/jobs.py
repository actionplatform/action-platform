"""What runs the job kind the agents module owns: the idle sessions sweep."""

from __future__ import annotations

from typing import Any

from app.modules.agents.kinds import AgentJob
from app.modules.agents.services.sweep import SessionSweep
from app.services.jobs.queue import JobQueue
from app.services.jobs.registry import JobServices, register


def agents_sweep(services: JobServices) -> Any:
    return lambda payload: SessionSweep(
        services.database, JobQueue(services.database)
    ).run()


def register_jobs() -> None:
    register(AgentJob.SWEEP, agents_sweep)

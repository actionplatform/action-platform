"""What runs each job kind the live module owns: the offline sweep and the prune."""

from __future__ import annotations

from typing import Any

from app.modules.live.kinds import LiveJob
from app.modules.live.services import LivePrune, OfflineSweep
from app.services.jobs.queue import JobQueue
from app.services.jobs.registry import JobServices, register


def live_sweep(services: JobServices) -> Any:
    return lambda payload: OfflineSweep(
        services.database, JobQueue(services.database)
    ).run()


def live_prune(services: JobServices) -> Any:
    return lambda payload: LivePrune(
        services.database, JobQueue(services.database)
    ).run()


def register_jobs() -> None:
    register(LiveJob.SWEEP, live_sweep)
    register(LiveJob.PRUNE, live_prune)

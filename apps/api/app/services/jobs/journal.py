"""The runs a job's dispatched targets started, kept in the job's payload under `dispatched`: what a worker that takes the job after another died follows instead of starting a new run."""

from __future__ import annotations

import json
import threading
import time
from typing import Any

from sqlalchemy import update

from app.core.db.database import Database
from app.core.db.models import Deployment, Job
from app.services.jobs.queue import loads


class JobJournal:
    def __init__(
        self,
        database: Database,
        job_id: str,
        stopping: threading.Event | None = None,
        following: set[str] | None = None,
    ) -> None:
        """`following` is the worker's set of jobs that only wait on a run they dispatched: the job is in it while it waits."""
        self.database = database
        self.job_id = job_id
        self.stopping = stopping
        self.following = following

    def known(self, target: str) -> dict[str, Any] | None:
        with self.database.session() as s:
            job = s.get(Job, self.job_id)
            runs = loads(job.payload if job else None).get("dispatched")
            found = runs.get(target) if isinstance(runs, dict) else None

            return dict(found) if isinstance(found, dict) else None

    def started(self, target: str, run: dict[str, Any]) -> None:
        """Store `run` for `target`; once it has a number, the job's running deployment of `target` links to it."""
        with self.database.session() as s:
            job = s.get(Job, self.job_id)

            if job is None:
                return

            payload = loads(job.payload)
            runs = payload.get("dispatched")
            payload["dispatched"] = {
                **(runs if isinstance(runs, dict) else {}),
                target: run,
            }
            job.payload = json.dumps(payload)

            if run.get("number") and run.get("url"):
                s.execute(
                    update(Deployment)
                    .where(
                        Deployment.job_id == self.job_id,
                        Deployment.target == target,
                        Deployment.status == "running",
                    )
                    .values(url=run["url"])
                )

    def wait(self, seconds: float) -> bool:
        if self.following is not None:
            self.following.add(self.job_id)

        try:
            if self.stopping is None:
                time.sleep(seconds)

                return False

            return self.stopping.wait(seconds)
        finally:
            if self.following is not None:
                self.following.discard(self.job_id)

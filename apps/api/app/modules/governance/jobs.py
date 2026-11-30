"""What runs each job kind governance owns: an approval's notices, the change an approval holds, the sweep."""

from __future__ import annotations

from typing import Any

from action_platform.runtime.settings import settings
from app.core.auth.crypto import Sealer
from app.modules.governance.kinds import ApprovalJob
from app.modules.governance.services.approvals import (
    ApprovalMail,
    ApprovalRequests,
    ApprovalSweep,
    ChangeRunner,
    approved_run,
    published,
)
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.services.integrations.plugins import PluginEvents
from app.services.jobs.queue import JobQueue
from app.services.jobs.registry import JobServices, register
from app.shared.db import Database


class GovernanceJobs:
    def __init__(
        self,
        database: Database,
        sealer: Sealer | None,
        registry: Registry,
        invites: Any = None,
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.registry = registry
        self.invites = invites
        self.configs = ConfigStore(database)

    @classmethod
    def of(cls, services: JobServices) -> GovernanceJobs:
        return cls(
            services.database, services.sealer, services.registry, services.invites
        )

    def approval_notify(self, payload: dict[str, Any]) -> Any:
        found = published(self.database, str(payload["event_id"]))
        queued = (
            PluginEvents(self.database, JobQueue(self.database), self.sealer).emit(
                *found
            )
            if found is not None
            else 0
        )
        mailer = getattr(self.invites, "mailer", None)
        mail = (
            ApprovalMail(self.database, mailer, settings.api.public_url)
            if mailer is not None
            else ApprovalMail.from_env(self.database, settings.api.public_url)
        )

        sent = mail.send(str(payload["request_id"]), str(payload["event_id"]))

        return {**sent, "plugins": queued}

    def approval_run(self, payload: dict[str, Any]) -> Any:
        """The change an approved request holds, run once while what it replaces is still what was shown."""
        approval = str(payload["approval"])
        approvals = ApprovalRequests(self.database, JobQueue(self.database))

        if approvals.approved(approval) is None:
            return {"approval": approval, "skipped": "the request is not approved"}

        reason = approvals.moved(approval)

        if reason is not None:
            reason = f"{reason} after it was approved; ask again"
            approvals.void(approval, reason)

            return {"approval": approval, "cancelled": reason}

        runner = ChangeRunner(
            self.database,
            self.sealer,
            self.registry,
            self.configs,
            JobQueue(self.database),
        )

        return approved_run(
            self.database,
            approval,
            payload,
            lambda done: runner.apply(
                str(payload["organization_id"]), payload["change"], done, approval
            ),
        )

    def approval_sweep(self, payload: dict[str, Any]) -> Any:
        queue = JobQueue(self.database)

        return ApprovalSweep(
            self.database, queue, ApprovalRequests(self.database, queue)
        ).run()


def register_jobs() -> None:
    register(ApprovalJob.RUN, lambda s: GovernanceJobs.of(s).approval_run)
    register(ApprovalJob.NOTIFY, lambda s: GovernanceJobs.of(s).approval_notify)
    register(ApprovalJob.SWEEP, lambda s: GovernanceJobs.of(s).approval_sweep)

"""The job kinds governance owns."""

from enum import StrEnum


class ApprovalJob(StrEnum):
    NOTIFY = "approval_notify"
    SWEEP = "approval_sweep"
    RUN = "approval_run"

"""The job kinds governance owns."""

from enum import StrEnum


class ApprovalKind(StrEnum):
    NOTIFY = "approval_notify"
    SWEEP = "approval_sweep"
    RUN = "approval_run"

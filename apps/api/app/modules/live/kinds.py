"""The job kinds the live module owns."""

from enum import StrEnum


class LiveJob(StrEnum):
    PRUNE = "live.prune"
    SWEEP = "live.sweep"

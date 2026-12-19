"""The job kinds the agents module owns."""

from enum import StrEnum


class AgentJob(StrEnum):
    SWEEP = "agents.sweep"

"""What Live answers the publisher: the outcome of a batch, and whether the account may publish."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open


class LiveRejection(Open):
    seq: int
    reason: str


class LiveBatchResult(Open):
    """`reason` of a rejection is `project_not_found`, `sharing_off`, `no_permission` or `invalid`; `last_seq` is the highest `seq` the platform has from the machine."""

    accepted: int
    duplicates: int
    rejected: list[LiveRejection] = []
    last_seq: int


class LiveProject(Open):
    id: str
    name: str
    enabled: bool


class LiveStatus(Open):
    can_publish: bool
    projects: list[LiveProject] = []

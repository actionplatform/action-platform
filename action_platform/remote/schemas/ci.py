"""CI servers, the CI linked to an app and its runs."""

from __future__ import annotations

from action_platform.remote.schemas.base import Open, UtcDateTime


class CiHostRow(Open):
    id: str
    kind: str
    name: str
    base_url: str
    username: str | None = None
    created_at: UtcDateTime


class CiHostTest(Open):
    ok: bool
    error: str | None = None


class CiLink(Open):
    kind: str
    ci_host_id: str | None = None
    job: str = ""


class CiRunRow(Open):
    id: str
    source: str
    number: int
    status: str
    name: str | None = None
    url: str | None = None
    branch: str | None = None
    sha: str | None = None
    trigger: str | None = None
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None
    synced_at: UtcDateTime


class CiRuns(Open):
    link: CiLink
    runs: list[CiRunRow]
    error: str | None = None
    total: int = 0
    page: int = 1
    per: int = 10


class CiStarted(Open):
    id: str
    url: str | None = None
    ref: str


class CiJob(Open):
    name: str
    kind: str
    label: str


class CiJobError(Open):
    job: str
    error: str


class CiPipelineRun(Open):
    job: str
    number: int
    status: str
    name: str | None = None
    url: str | None = None
    branch: str | None = None
    sha: str | None = None
    trigger: str | None = None
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None


class CiPipelines(Open):
    kind: str
    jobs: list[CiJob]
    runs: list[CiPipelineRun]
    errors: list[CiJobError] = []


class CiCheck(Open):
    name: str
    status: str
    url: str | None = None
    run: int | None = None
    job: str | None = None
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None


class CiChecks(Open):
    kind: str
    ref: str
    checks: list[CiCheck]


class CiLogChunk(Open):
    text: str
    next_start: int
    more: bool
    truncated: bool = False
    start: int = 0
    size: int | None = None

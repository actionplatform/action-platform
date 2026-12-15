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
    problem: str | None = None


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
    job: str = ""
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


class CiRunAction(Open):
    number: int
    job: str = ""
    action: str
    url: str | None = None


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
    elapsed_ms: int | None = None


class CiChecks(Open):
    kind: str
    ref: str
    checks: list[CiCheck]
    problems: list[str] = []


class CiLogChunk(Open):
    text: str
    next_start: int
    more: bool
    truncated: bool = False
    start: int = 0
    size: int | None = None


class CiStage(Open):
    id: str
    name: str
    status: str
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None
    parent_id: str | None = None


class CiChange(Open):
    sha: str | None = None
    author: str | None = None
    message: str | None = None


class CiPendingInput(Open):
    id: str
    message: str


class CiRunDetail(Open):
    run: CiPipelineRun
    job: CiJob
    parameters: dict[str, str] = {}
    causes: list[str] = []
    changes: list[CiChange] = []
    stages: list[CiStage] | None = None
    pending_inputs: list[CiPendingInput] | None = None
    waiting: str | None = None


class CiAppRef(Open):
    project_id: str
    app_id: str
    name: str
    job: str


class CiQueueRow(Open):
    since: UtcDateTime | None = None
    why: str | None = None
    app: CiAppRef | None = None


class CiExecutorRow(Open):
    node: str
    busy: bool
    number: int | None = None
    app: CiAppRef | None = None


class CiHostActivity(Open):
    id: str
    name: str
    kind: str
    queue: list[CiQueueRow] | None = None
    executors: list[CiExecutorRow] | None = None
    error: str | None = None

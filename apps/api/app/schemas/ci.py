"""CI servers and the runs of an app."""

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class CiHostRow(BaseModel):
    id: str
    kind: str
    name: str
    base_url: str
    username: str | None = None
    created_at: UtcDateTime
    problem: str | None = None


class AddCiHostRequest(BaseModel):
    kind: str
    name: str | None = ""
    base_url: str
    token: str
    username: str | None = ""


class CiLink(BaseModel):
    kind: str
    ci_host_id: str | None = None
    job: str = ""
    deploys: bool = False


class CiLinkRequest(BaseModel):
    ci_host_id: str | None = None
    job: str = ""


class CiRunRow(BaseModel):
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


class CiRuns(BaseModel):
    link: CiLink
    runs: list[CiRunRow]
    error: str | None = None
    total: int = 0
    page: int = 1
    per: int = 10


class CiStartRequest(BaseModel):
    ref: str


class CiStarted(BaseModel):
    id: str
    url: str | None = None
    ref: str


class CiRunAction(BaseModel):
    number: int
    job: str = ""
    action: str
    url: str | None = None


class CiJob(BaseModel):
    name: str
    kind: str
    label: str


class CiJobError(BaseModel):
    job: str
    error: str


class CiPipelineRun(BaseModel):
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


class CiPipelines(BaseModel):
    kind: str
    jobs: list[CiJob]
    runs: list[CiPipelineRun]
    errors: list[CiJobError] = []
    total: int = 0
    page: int = 1
    per: int = 0


class CiCheck(BaseModel):
    name: str
    status: str
    url: str | None = None
    run: int | None = None
    job: str | None = None
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None
    elapsed_ms: int | None = None


class CiChecks(BaseModel):
    kind: str
    ref: str
    checks: list[CiCheck]
    problems: list[str] = []


class CiStage(BaseModel):
    id: str
    name: str
    status: str
    started_at: UtcDateTime | None = None
    duration_ms: int | None = None
    parent_id: str | None = None


class CiChange(BaseModel):
    sha: str
    author: str | None = None
    message: str = ""


class CiPendingInput(BaseModel):
    id: str
    message: str


class CiSupports(BaseModel):
    log: bool = False
    tests: bool = False
    artifacts: bool = False


class CiRunDetail(BaseModel):
    run: CiPipelineRun
    job: CiJob
    parameters: dict[str, str] = {}
    causes: list[str] = []
    changes: list[CiChange] = []
    stages: list[CiStage] | None = None
    pending_inputs: list[CiPendingInput] | None = None
    waiting: str | None = None
    supports: CiSupports


class CiFixPromptView(BaseModel):
    markdown: str


class CiLogChunk(BaseModel):
    text: str
    next_start: int
    more: bool
    truncated: bool = False
    start: int = 0
    size: int | None = None


class CiTestFailure(BaseModel):
    name: str
    class_name: str = ""
    message: str = ""
    stack: str = ""


class CiTestReport(BaseModel):
    total: int
    passed: int
    failed: int
    skipped: int
    failures: list[CiTestFailure]


class CiTests(BaseModel):
    report: CiTestReport | None = None


class CiArtifact(BaseModel):
    path: str
    size: int | None = None


class CiArtifacts(BaseModel):
    artifacts: list[CiArtifact]


class CiAppRef(BaseModel):
    project_id: str
    app_id: str
    name: str
    job: str


class CiQueueRow(BaseModel):
    since: UtcDateTime | None = None
    why: str | None = None
    app: CiAppRef | None = None


class CiExecutorRow(BaseModel):
    node: str
    busy: bool
    number: int | None = None
    app: CiAppRef | None = None


class CiHostActivity(BaseModel):
    id: str
    name: str
    kind: str
    queue: list[CiQueueRow] | None = None
    executors: list[CiExecutorRow] | None = None
    error: str | None = None


class CiActivity(BaseModel):
    hosts: list[CiHostActivity]


class CiActivityPage(CiActivity):
    total: int
    page: int
    per: int


class CiDeployRun(BaseModel):
    target: str
    run: CiPipelineRun


class CiDeployRuns(BaseModel):
    runs: list[CiDeployRun]

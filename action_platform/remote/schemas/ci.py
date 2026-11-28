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

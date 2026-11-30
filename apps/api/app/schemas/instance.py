"""The platform's health: what anyone may probe, and what an organization's owner sees of it."""

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    database: bool
    migrations: bool
    workers: dict[str, bool]


class QueueRow(BaseModel):
    kind: str
    group: str
    queued: int
    running: int
    oldest_queued_seconds: int | None = None
    worker_running: bool


class SmtpOut(BaseModel):
    configured: bool


class OAuthAppState(BaseModel):
    provider: str
    configured: bool


class Integrations(BaseModel):
    smtp: SmtpOut
    oauth_apps: list[OAuthAppState]


class InstanceHealthOut(Health):
    version: str
    api: str
    queue: list[QueueRow]
    integrations: Integrations


class TestEmailOut(BaseModel):
    sent: bool
    to: str
    error: str | None = None

"""The public operations of the platform: each is `<resource> <verb>` in the CLI and `<resource>_<verb>` in the MCP, declared once here."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Status(str, Enum):
    """The one lifecycle every deployment, pipeline run and long operation reports, whatever runs it."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"
    WAITING_APPROVAL = "waiting_approval"


WORDS: dict[str, Status] = {
    "queued": Status.QUEUED,
    "running": Status.RUNNING,
    "rolling_back": Status.RUNNING,
    "success": Status.SUCCEEDED,
    "verified": Status.SUCCEEDED,
    "done": Status.SUCCEEDED,
    "failure": Status.FAILED,
    "failed": Status.FAILED,
    "aborted": Status.FAILED,
    "cancelled": Status.CANCELED,
    "canceled": Status.CANCELED,
}

ACTIVE = ("queued", "running", "rolling_back", "waiting")


def status_of(word: str) -> Status | None:
    """The lifecycle status a deployment or job word stands for; None when no mapping is clear."""
    return WORDS.get(word)


def shown(word: str) -> str:
    """What a user reads for a deployment or job word: the lifecycle status, or the word itself when none is clear."""
    status = status_of(word)

    return status.value if status else word


@dataclass(frozen=True)
class Operation:
    resource: str
    verb: str
    mutating: bool
    legacy_cli: tuple[str, ...] = ()
    legacy_mcp: tuple[str, ...] = ()

    @property
    def tool(self) -> str:
        return f"{self.resource}_{self.verb}"

    @property
    def command(self) -> str:
        return f"{self.resource} {self.verb}"


READS = "read"
WRITES = "write"

SPEC: dict[str, dict[str, str]] = {
    "releases": {
        "create": WRITES,
        "list": READS,
        "get": READS,
        "notes": WRITES,
        "readiness": READS,
    },
    "deployments": {
        "create": WRITES,
        "list": READS,
        "get": READS,
        "status": READS,
        "logs": READS,
        "wait": READS,
        "rollback": WRITES,
        "destroy": WRITES,
        "record": WRITES,
        "readiness": READS,
    },
    "pipelines": {
        "list": READS,
        "get": READS,
        "runs": READS,
        "run": WRITES,
        "logs": READS,
        "cancel": WRITES,
        "retry": WRITES,
        "queue": READS,
        "checks": READS,
    },
    "scopes": {
        "list": READS,
        "get": READS,
        "create": WRITES,
        "update": WRITES,
        "delete": WRITES,
    },
    "logs": {"query": READS, "tail": READS},
    "metrics": {"query": READS, "delivery": READS},
    "traces": {"list": READS, "get": READS},
    "alerts": {"list": READS, "get": READS},
}

LEGACY_CLI: dict[str, tuple[str, ...]] = {}

LEGACY_MCP: dict[str, tuple[str, ...]] = {
    "metrics_delivery": ("insights",),
    "scopes_list": ("list_scopes",),
    "scopes_create": ("create_scope",),
    "scopes_update": ("update_scope",),
    "scopes_delete": ("delete_scope",),
    "releases_create": ("release",),
    "releases_list": ("app_releases",),
    "releases_notes": ("release_notes",),
    "releases_readiness": ("release_readiness",),
    "deployments_create": ("deploy",),
    "deployments_list": ("list_deployments",),
    "deployments_rollback": ("rollback",),
    "deployments_record": ("record_deployment",),
    "deployments_readiness": ("readiness",),
    "pipelines_runs": ("ci_runs",),
    "pipelines_get": ("ci_run", "get_ci_run"),
    "pipelines_logs": ("ci_log", "get_ci_run_log"),
    "pipelines_queue": ("ci_queue", "get_ci_queue"),
    "pipelines_run": ("run_ci",),
    "pipelines_checks": ("get_ci_checks",),
}

OPERATIONS: dict[str, Operation] = {
    f"{resource}_{verb}": Operation(
        resource=resource,
        verb=verb,
        mutating=kind == WRITES,
        legacy_cli=LEGACY_CLI.get(f"{resource}_{verb}", ()),
        legacy_mcp=LEGACY_MCP.get(f"{resource}_{verb}", ()),
    )
    for resource, verbs in SPEC.items()
    for verb, kind in verbs.items()
}

RESOURCES = tuple(SPEC)


def operation(resource: str, verb: str) -> Operation:
    """The declared operation; an undeclared one is a bug in the caller, not a user error."""
    return OPERATIONS[f"{resource}_{verb}"]


def of_resource(resource: str) -> tuple[Operation, ...]:
    return tuple(op for op in OPERATIONS.values() if op.resource == resource)

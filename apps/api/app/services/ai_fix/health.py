"""Whether Fix with AI can run: each worker that takes `ai_fix` checks its sandbox with its heartbeat, the API reads what the live ones reported."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass

from app.services.ai_fix.sandbox import (
    CONTAINER,
    PROCESS,
    PROCESS_ISOLATION,
    Run,
    SandboxConfig,
)
from app.services.jobs.kinds import Kind

READY = "ready"
UNAVAILABLE = "unavailable"
CHECK_SECONDS = 10
PROCESS_NETWORK = (
    "not isolated: install, relock, build, test and lint all reach the open network"
)


def container_network(network: str) -> str:
    return f"build, test and lint run with no network; install and relock reach the open network through the Docker network {network}, not only the package registries"


@dataclass(frozen=True)
class SandboxHealth:
    status: str
    reason: str = ""
    isolation: str = ""
    network: str = ""

    @property
    def ready(self) -> bool:
        return self.status == READY

    def as_dict(self) -> dict[str, str]:
        return asdict(self)

    @classmethod
    def of(cls, raw: str | None) -> SandboxHealth | None:
        try:
            data = json.loads(raw or "")
        except ValueError:
            return None

        if not isinstance(data, dict) or data.get("status") not in (READY, UNAVAILABLE):
            return None

        return cls(
            str(data["status"]),
            str(data.get("reason") or ""),
            str(data.get("isolation") or ""),
            str(data.get("network") or ""),
        )


def check_sandbox(
    config: SandboxConfig,
    run: Run = subprocess.run,
    which: Callable[[str], str | None] = shutil.which,
) -> SandboxHealth:
    """What this worker's sandbox can do now: `process` always runs; `container` needs the docker CLI and a daemon that answers."""
    if config.kind == PROCESS:
        return SandboxHealth(READY, "", PROCESS_ISOLATION, PROCESS_NETWORK)

    isolation = f"{CONTAINER} (ghcr.io/actionplatform/build-<language>)"
    network = container_network(config.network)

    if which("docker") is None:
        return SandboxHealth(
            UNAVAILABLE, "the worker has no docker CLI", isolation, network
        )

    where = config.docker_host or "the worker's default Docker socket"
    env = {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}

    if config.docker_host:
        env["DOCKER_HOST"] = config.docker_host

    try:
        done = run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            env=env,
            capture_output=True,
            timeout=CHECK_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        done = None

    if done is not None and done.returncode == 0:
        return SandboxHealth(READY, "", isolation, network)

    hint = (
        ""
        if config.docker_host
        else ": set AP_AI_SANDBOX_DOCKER_HOST on the worker to a Docker daemon it can reach"
    )

    return SandboxHealth(
        UNAVAILABLE,
        f"the Docker daemon at {where} does not answer{hint}",
        isolation,
        network,
    )


def sandbox_status(reports: Iterable[tuple[str, str | None]]) -> SandboxHealth:
    """The sandbox as the API sees it from the live workers' heartbeats (their kinds, their report): ready when one taking `ai_fix` reports ready."""
    seen: list[SandboxHealth] = []

    for kinds, raw in reports:
        if Kind.AI_FIX not in [k for k in (kinds or "").split(",") if k]:
            continue

        health = SandboxHealth.of(raw)

        if health is None:
            seen.append(
                SandboxHealth(
                    UNAVAILABLE,
                    "a worker taking ai_fix has not checked its sandbox yet",
                )
            )
            continue

        if health.ready:
            return health

        seen.append(health)

    if not seen:
        return SandboxHealth(UNAVAILABLE, "no live worker takes ai_fix jobs")

    return seen[0]


__all__ = [
    "READY",
    "UNAVAILABLE",
    "SandboxHealth",
    "check_sandbox",
    "sandbox_status",
]

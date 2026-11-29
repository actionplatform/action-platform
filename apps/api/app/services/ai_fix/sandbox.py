"""Where a Fix with AI agent runs the app's commands: a container of the images-base build image with only the checkout copied in, or, when the operator chose it, a plain process with a scrubbed environment and resource limits."""

from __future__ import annotations

import io
import logging
import os
import shutil
import signal
import subprocess
import tarfile
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from action_platform.abc.sandbox import CommandResult, Sandbox
from action_platform.core.ai.tools.commands import app_commands
from action_platform.core.ai.tools.files import SKIPPED
from action_platform.core.exception import ActionPlatformError

log = logging.getLogger(__name__)

CONTAINER = "container"
PROCESS = "process"
IMAGE = "ghcr.io/actionplatform/build-{language}:{tag}"
IMAGE_LANGUAGES = {"kotlin": "java"}
WORKDIR = "/tmp/w"
PROCESS_ISOLATION = "process (no network or filesystem isolation)"
KEPT_ENV = ("PATH", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR")
Run = Callable[..., subprocess.CompletedProcess]


@dataclass(frozen=True)
class Limits:
    cpus: float = 2.0
    memory_mb: int = 4096
    pids: int = 512
    seconds: float = 900.0
    file_mb: int = 1024


@dataclass(frozen=True)
class SandboxConfig:
    """`AP_AI_SANDBOX` picks the isolation (`container`, the default, or `process`); `AP_AI_SANDBOX_DOCKER_HOST` the Docker daemon the containers run on; `AP_AI_SANDBOX_NETWORK` the network install and relock reach the registries through."""

    kind: str = CONTAINER
    docker_host: str = ""
    network: str = "bridge"
    limits: Limits = field(default_factory=Limits)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> SandboxConfig:
        env = dict(os.environ if env is None else env)
        kind = (env.get("AP_AI_SANDBOX") or CONTAINER).strip().lower()

        if kind not in (CONTAINER, PROCESS):
            raise ActionPlatformError(
                f"AP_AI_SANDBOX is {CONTAINER} or {PROCESS}, not {kind}"
            )

        return cls(
            kind=kind,
            docker_host=env.get("AP_AI_SANDBOX_DOCKER_HOST", ""),
            network=env.get("AP_AI_SANDBOX_NETWORK") or "bridge",
            limits=Limits(
                cpus=float(env.get("AP_AI_SANDBOX_CPUS") or 2.0),
                memory_mb=int(env.get("AP_AI_SANDBOX_MEMORY_MB") or 4096),
                seconds=float(env.get("AP_AI_SANDBOX_COMMAND_SECONDS") or 900),
            ),
        )


def scrubbed(home: Path) -> dict[str, str]:
    """No variable of the worker reaches a command: only the path, the locale and the certificates, with a home and caches inside the sandbox."""
    env = {k: os.environ[k] for k in KEPT_ENV if k in os.environ}

    return env | {
        "HOME": str(home),
        "TMPDIR": str(home / "tmp"),
        "XDG_CACHE_HOME": str(home / "cache"),
        "CI": "true",
        "COREPACK_ENABLE_DOWNLOAD_PROMPT": "0",
    }


def image_of(root: Path, version: str = "") -> str:
    language = app_commands(root).language

    if not language:
        raise ActionPlatformError(
            "platform.toml names no [project] language the build images cover"
        )

    return IMAGE.format(
        language=IMAGE_LANGUAGES.get(language, language), tag=version or "latest"
    )


class ProcessSandbox(Sandbox):
    """Commands as child processes of the worker: scrubbed environment, CPU, data-memory and file-size limits, the whole process group killed on timeout. It cannot keep a command offline or away from files the worker's user can read; `isolation` says so."""

    isolation = PROCESS_ISOLATION

    def __init__(self, root: Path, folder: Path, limits: Limits | None = None) -> None:
        self.root = Path(root)
        self.folder = Path(folder)
        self.limits = limits or Limits()
        self.home = self.folder / "home"

        for path in (self.home / "tmp", self.home / "cache"):
            path.mkdir(parents=True, exist_ok=True)

    def _limit(self) -> None:
        """CPU seconds, data memory and file size of the child; a limit the system does not let a process set (data memory on macOS) is left as it is."""
        import resource

        for kind, value in (
            (resource.RLIMIT_CPU, int(self.limits.seconds)),
            (resource.RLIMIT_DATA, self.limits.memory_mb * 1024 * 1024),
            (resource.RLIMIT_FSIZE, self.limits.file_mb * 1024 * 1024),
        ):
            try:
                resource.setrlimit(kind, (value, value))
            except (ValueError, OSError):
                continue

    def run(
        self,
        argv: Sequence[str],
        network: bool = False,
        timeout: float | None = None,
        cwd: str = "",
    ) -> CommandResult:
        started = time.monotonic()
        limit = min(timeout or self.limits.seconds, self.limits.seconds)

        try:
            process = subprocess.Popen(
                list(argv),
                cwd=self.root / cwd,
                env=scrubbed(self.home),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                start_new_session=True,
                preexec_fn=self._limit,
            )
        except FileNotFoundError:
            return CommandResult(tuple(argv), 127, "", f"{argv[0]}: not found", 0.0)

        try:
            stdout, stderr = process.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()

            return CommandResult(
                tuple(argv), -9, stdout, stderr, time.monotonic() - started, True
            )

        return CommandResult(
            tuple(argv),
            process.returncode,
            stdout,
            stderr,
            time.monotonic() - started,
        )

    def close(self) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)


class ContainerSandbox(Sandbox):
    """One container of the build image per session, with only the checkout copied in: no worker variable, file or credential inside it. Before a command the checkout is copied in; after it, what changed comes back, dependency and build folders left inside. Offline commands run with the container disconnected from every network."""

    def __init__(
        self,
        root: Path,
        folder: Path,
        image: str,
        config: SandboxConfig | None = None,
        run: Run = subprocess.run,
    ) -> None:
        self.root = Path(root)
        self.folder = Path(folder)
        self.image = image
        self.config = config = config or SandboxConfig()
        self.limits = config.limits
        self._run = run
        self.name = f"ap-ai-{uuid.uuid4().hex[:12]}"
        self.isolation = f"container {image}"
        self.online = True
        self._docker(
            [
                "run",
                "-d",
                "--name",
                self.name,
                "--network",
                config.network,
                "--cpus",
                str(self.limits.cpus),
                "--memory",
                f"{self.limits.memory_mb}m",
                "--pids-limit",
                str(self.limits.pids),
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--user",
                f"{os.getuid()}:{os.getgid()}",
                "--env",
                "HOME=/tmp",
                "--env",
                "CI=true",
                "--entrypoint",
                "sleep",
                image,
                "infinity",
            ],
            timeout=600,
        )
        self._docker(["exec", self.name, "mkdir", "-p", WORKDIR])

    def _env(self) -> dict[str, str]:
        env = {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}

        if self.config.docker_host:
            env["DOCKER_HOST"] = self.config.docker_host

        return env

    def _docker(
        self, args: list[str], timeout: float = 120, input: bytes | None = None
    ) -> subprocess.CompletedProcess:
        try:
            done = self._run(
                ["docker", *args],
                env=self._env(),
                capture_output=True,
                input=input,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as e:
            raise ActionPlatformError(
                "Fix with AI runs in a container and the worker has no docker CLI"
            ) from e

        if done.returncode != 0 and args[0] in ("run", "cp"):
            raise ActionPlatformError(
                f"docker {args[0]} failed: {_text(done.stderr).strip()[-500:]}"
            )

        return done

    def _network(self, online: bool) -> None:
        if online == self.online:
            return

        verb = "connect" if online else "disconnect"
        self._docker(["network", verb, self.config.network, self.name])
        self.online = online

    def _push(self) -> None:
        self._docker(["cp", "-a", f"{self.root}/.", f"{self.name}:{WORKDIR}"], 600)

    def _pull(self) -> None:
        excluded = [f"--exclude={d}" for d in sorted(SKIPPED)]
        done = self._docker(
            ["exec", self.name, "tar", "-cf", "-", *excluded, "-C", WORKDIR, "."],
            600,
        )

        if done.returncode != 0:
            raise ActionPlatformError(
                f"the checkout could not be read back: {_text(done.stderr)[-300:]}"
            )

        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
            archive.extractall(self.root, filter="data")

    def run(
        self,
        argv: Sequence[str],
        network: bool = False,
        timeout: float | None = None,
        cwd: str = "",
    ) -> CommandResult:
        started = time.monotonic()
        limit = min(timeout or self.limits.seconds, self.limits.seconds)
        self._push()
        self._network(network)
        workdir = f"{WORKDIR}/{cwd}" if cwd else WORKDIR

        try:
            done = self._docker(
                ["exec", "--workdir", workdir, self.name, *argv], timeout=limit
            )
        except subprocess.TimeoutExpired:
            self._docker(["restart", "-t", "0", self.name], 120)
            self.online = True

            return CommandResult(
                tuple(argv), -9, "", "", time.monotonic() - started, True
            )

        self._pull()

        return CommandResult(
            tuple(argv),
            done.returncode,
            _text(done.stdout),
            _text(done.stderr),
            time.monotonic() - started,
        )

    def close(self) -> None:
        try:
            self._docker(["rm", "-f", self.name])
        finally:
            shutil.rmtree(self.folder, ignore_errors=True)


def _text(data: Any) -> str:
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")

    return data or ""


def open_sandbox(
    root: Path, folder: Path, config: SandboxConfig, version: str = ""
) -> Sandbox:
    if config.kind == PROCESS:
        return ProcessSandbox(root, folder, config.limits)

    return ContainerSandbox(root, folder, image_of(root, version), config)


__all__ = [
    "CONTAINER",
    "PROCESS",
    "PROCESS_ISOLATION",
    "ContainerSandbox",
    "Limits",
    "ProcessSandbox",
    "SandboxConfig",
    "image_of",
    "open_sandbox",
    "scrubbed",
]

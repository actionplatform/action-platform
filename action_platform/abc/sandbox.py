"""Sandbox ABC: a working copy an agent edits and the commands it runs there, apart from the host that runs it."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    code: int
    stdout: str = ""
    stderr: str = ""
    seconds: float = 0.0
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.code == 0 and not self.timed_out

    @property
    def output(self) -> str:
        return "\n".join(part for part in (self.stdout, self.stderr) if part)


class Sandbox(ABC):
    """`root` is the checkout on the host; `run` executes there with no host credentials, within the limits of the implementation. `isolation` names how (`process`, `container <image>`)."""

    root: Path
    isolation: str = ""

    @abstractmethod
    def run(
        self,
        argv: Sequence[str],
        network: bool = False,
        timeout: float | None = None,
        cwd: str = "",
    ) -> CommandResult:
        """`argv` in `root` (or `cwd` under it); `network` False keeps it offline where the implementation can."""

    @abstractmethod
    def close(self) -> None:
        """Remove the checkout and whatever the sandbox started."""

    def __enter__(self) -> Sandbox:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


__all__ = ["CommandResult", "Sandbox"]

"""Running a command whose output someone may be following: stdout and stderr merged, every line emitted to the log sink as it arrives, the tail kept for the error."""

from __future__ import annotations

import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from action_platform.runtime.logging import emit

TAIL = 60


@dataclass
class Completed:
    returncode: int
    output: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def resolve(args: list[str]) -> list[str]:
    """`args` with the program replaced by its full path from `shutil.which`, so `npm` finds `npm.cmd` on Windows; an unknown program keeps its name."""
    found = shutil.which(args[0]) if args else None

    return [found, *args[1:]] if found else list(args)


def stream(
    args: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    tail: int = TAIL,
) -> Completed:
    emit("$ " + " ".join(_shown(a) for a in args))
    process = subprocess.Popen(
        resolve(args),
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    last: deque[str] = deque(maxlen=tail)

    assert process.stdout is not None

    for line in process.stdout:
        line = line.rstrip("\n")
        last.append(line)
        emit(line)

    process.stdout.close()
    code = process.wait()

    return Completed(code, "\n".join(last))


def _shown(arg: str) -> str:
    return arg if len(arg) <= 120 else arg[:117] + "…"

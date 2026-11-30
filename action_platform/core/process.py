"""Running a command whose output someone may be following: stdout and stderr merged, every line emitted to the log sink as it arrives, the error excerpt kept."""

from __future__ import annotations

import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from action_platform.runtime.logging import emit

TAIL = 60
EXCERPT = 450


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


def excerpt(lines: list[str], limit: int = EXCERPT) -> str:
    """The error part of a command's output: blank lines dropped, a line repeated by the tool kept once (its last place), then whole lines from the end while they fit in `limit` characters. A single line longer than `limit` is cut at a word with an ellipsis."""
    seen: set[str] = set()
    unique: list[str] = []

    for line in reversed([x.rstrip() for x in lines if x.strip()]):
        if line not in seen:
            seen.add(line)
            unique.append(line)

    kept: list[str] = []
    size = 0

    for line in unique:
        size += len(line) + (1 if kept else 0)

        if size > limit:
            break

        kept.append(line)

    if not kept and unique:
        kept.append(unique[0][: limit - 1].rsplit(" ", 1)[0] + "…")

    return "\n".join(reversed(kept))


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

    return Completed(code, excerpt(list(last)))


def _shown(arg: str) -> str:
    return arg if len(arg) <= 120 else arg[:117] + "…"

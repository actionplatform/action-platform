"""A sandbox for tests: commands answered from a script, every call recorded."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from action_platform.abc.sandbox import CommandResult, Sandbox

Answer = CommandResult | Callable[[Sequence[str]], CommandResult]


class ScriptedSandbox(Sandbox):
    isolation = "test"

    def __init__(self, root: Path, answers: dict[str, Answer] | None = None) -> None:
        self.root = Path(root)
        self.answers = answers or {}
        self.calls: list[tuple[tuple[str, ...], bool, str]] = []

    def run(
        self,
        argv: Sequence[str],
        network: bool = False,
        timeout: float | None = None,
        cwd: str = "",
    ) -> CommandResult:
        self.calls.append((tuple(argv), network, cwd))

        if argv[0] == "git":
            done = subprocess.run(
                list(argv),
                cwd=self.root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )

            return CommandResult(tuple(argv), done.returncode, done.stdout, done.stderr)

        answer = self.answers.get(" ".join(argv), CommandResult(tuple(argv), 0, "ok"))

        return answer(argv) if callable(answer) else answer

    def close(self) -> None:
        self.closed = True


def repo(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    for args in (
        ["init", "-q"],
        ["add", "-A"],
        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    return root

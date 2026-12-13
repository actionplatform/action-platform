"""The git hooks: each hook file is a POSIX sh shim that runs `python -m action_platform hook <name>` with the interpreter the platform was installed with; the checks themselves run here, through the git-flow rules."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.flow.local.repository import Repository

MARK = "# action-platform hook"
NAMES = ("pre-commit", "commit-msg", "pre-push")
LEGACY = ("gitflow.sh",)
LEGACY_MARK = "gitflow_check"
PREVIOUS = ".pre-action-platform"
SIBLING = re.compile(r'\$\(dirname "?\$0"?\)/([\w.-]+)')
INTERPRETER = re.compile(r"^python='((?:[^']|'\\'')*)'$", re.MULTILINE)

RUN = """\
"$python" -m action_platform hook {name} "$@" || exit $?
previous="$0.pre-action-platform"
if [ -x "$previous" ]; then
  exec "$previous" "$@"
fi
exit 0
"""

RUN_WITH_STDIN = """\
input=$(cat)
printf '%s\\n' "$input" | "$python" -m action_platform hook {name} "$@" || exit $?
previous="$0.pre-action-platform"
if [ -x "$previous" ]; then
  printf '%s\\n' "$input" | "$previous" "$@"
  exit $?
fi
exit 0
"""

READS_STDIN = {"pre-push"}


class HooksError(ActionPlatformError):
    """The git hooks cannot be installed as working files."""


@dataclass(frozen=True)
class Fault:
    hook: str
    problem: str

    def __str__(self) -> str:
        return f"git hook {self.hook}: {self.problem}"


def interpreter() -> str:
    return Path(sys.executable).as_posix()


def shim(name: str, python: str | None = None) -> str:
    """The hook file for `name`: plain POSIX sh, so git runs it the same through Git for Windows' bundled sh and a native /bin/sh."""
    python = python or interpreter()
    quoted = "'" + python.replace("'", "'\\''") + "'"
    body = RUN_WITH_STDIN if name in READS_STDIN else RUN

    return (
        "#!/bin/sh\n"
        f"{MARK}\n"
        f"python={quoted}\n"
        'if [ ! -x "$python" ]; then\n'
        '  echo "action-platform: $python is gone; run action-platform install again to refresh the git hooks" >&2\n'
        "  exit 1\n"
        "fi\n" + body.format(name=name)
    )


def pre_commit(repo: Repository) -> list[str]:
    problem = gitflow.check_branch(repo.branch)

    return [problem] if problem else []


def commit_msg(repo: Repository, message_file: str | Path) -> list[str]:
    source = Path(message_file)
    subject = ""
    text = ""

    if source.is_file():
        lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = [line for line in lines if not line.startswith("#")]
        text = "\n".join(lines)
        subject = lines[0] if lines else ""

    problems = [gitflow.check_commit(text or subject)]

    if repo.ref_exists("HEAD"):
        problems.append(gitflow.check_protected(repo.branch, subject))

    return [p for p in problems if p]


def pre_push(repo: Repository, updates: Iterable[str]) -> list[str]:
    """Each `<local ref> <local sha> <remote ref> <remote sha>` line git feeds pre-push: the branch name, and on a protected branch every commit being pushed."""
    protected = gitflow.current().protected
    problems: list[str] = []

    for line in updates:
        fields = line.split()

        if len(fields) < 4:
            continue

        _, local_sha, remote_ref, remote_sha = fields[:4]

        if not remote_ref.startswith("refs/heads/"):
            continue

        branch = remote_ref.removeprefix("refs/heads/")
        problem = gitflow.check_branch(branch)

        if problem:
            problems.append(problem)

        if branch not in protected or _zero(local_sha):
            continue

        revision = local_sha if _zero(remote_sha) else f"{remote_sha}..{local_sha}"
        result = repo.attempt(["log", "--format=%s", revision])

        if result.returncode != 0:
            continue

        for subject in result.stdout.splitlines():
            problem = gitflow.check_protected(branch, subject) if subject else None

            if problem:
                problems.append(problem)

    return problems


def _zero(sha: str) -> bool:
    return set(sha) == {"0"}


def inspect(directory: Path) -> list[Fault]:
    """Every hook present in `directory` that git would run into a failure: not executable, calling a sibling script that is missing or not executable, or a shim whose interpreter is gone."""
    faults: list[Fault] = []

    for name in NAMES:
        for hook in (name, f"{name}{PREVIOUS}"):
            faults.extend(_inspect_one(directory, hook))

    return faults


def _inspect_one(directory: Path, hook: str) -> list[Fault]:
    path = directory / hook

    if not path.is_file():
        return []

    if not os.access(path, os.X_OK):
        return [Fault(hook, "is not executable")]

    text = path.read_text(encoding="utf-8", errors="replace")
    faults: list[Fault] = []

    for script in dict.fromkeys(SIBLING.findall(text)):
        target = directory / script

        if not target.is_file():
            faults.append(Fault(hook, f"calls {script}, which does not exist"))
        elif not os.access(target, os.X_OK):
            faults.append(Fault(hook, f"calls {script}, which is not executable"))

    found = INTERPRETER.search(text) if MARK in text else None

    if found:
        python = found.group(1).replace("'\\''", "'")

        if not os.access(python, os.X_OK):
            faults.append(Fault(hook, f"runs {python}, which is gone"))

    return faults

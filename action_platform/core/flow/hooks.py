"""The git hooks: each hook file is a POSIX sh shim that runs `python -m action_platform hook <name>` with the interpreter the platform was installed with; the checks themselves run here, through the git-flow rules."""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

from action_platform.core.flow import gitflow
from action_platform.core.flow.local.repository import Repository

MARK = "# action-platform hook"
NAMES = ("pre-commit", "commit-msg", "pre-push")
LEGACY = ("gitflow.sh",)
LEGACY_MARK = "gitflow_check"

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

    if source.is_file():
        lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
        subject = lines[0] if lines else ""

    problems = [gitflow.check_commit(subject)]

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

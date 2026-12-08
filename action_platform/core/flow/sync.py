"""Whether develop holds everything the stable branch has: the commits of `main`/`master` whose content a release from develop would undo, and the refusal that lists them."""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.exception import ReleaseError
from action_platform.core.flow import gitflow as rules
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.local.git import git_env
from action_platform.core.flow.local.repo.runner import GitCommands
from action_platform.core.flow.local.repository import Repository
from action_platform.core.process import resolve

SHOWN = 20


class BehindError(ReleaseError):
    """A release from `base` that lacks the `missing` commits of `stable`."""

    def __init__(
        self, base: str, stable: str, missing: list[Missing], pending: str = ""
    ) -> None:
        self.base = base
        self.stable = stable
        self.missing = missing
        super().__init__(refusal(base, stable, missing, pending))


def stable_of(branches: Iterable[str]) -> str | None:
    names = set(branches)

    return next((b for b in rules.STABLE if b in names), None)


def behind(repo: GitCommands, base: str, stable: str) -> list[Missing]:
    """The commits of `stable` whose change `base` does not hold, oldest first. Nothing when merging `stable` into `base` leaves the tree of `base` as it is; otherwise the commits, merges left out, that are not on `base` and whose patch-id no commit of `base` (a merge compared with its first parent) shares."""
    if _absorbed(repo, base, stable):
        return []

    present = set(_patch_ids(repo, ["--diff-merges=first-parent", f"{stable}..{base}"]))
    candidates = _rows(repo, ["--no-merges", f"{base}..{stable}"])
    ids = _patch_ids(repo, ["--no-merges", f"{base}..{stable}"], by_commit=True)

    return [
        Missing(sha, subject)
        for sha, subject in candidates
        if sha in ids and ids[sha] not in present
    ]


def listed(reader: ReadsRepository, repo: str, base: str, stable: str) -> list[Missing]:
    """What the host's compare says `stable` has beyond `base`, merge commits left out: the quick answer, before any clone."""
    return [
        Missing(r.sha, r.subject)
        for r in reversed(reader.compare(repo, base, stable))
        if not r.subject.startswith("Merge ")
    ]


@dataclass
class Survey:
    """What `stable` has that `base` lacks, and the files a merge of `stable` into `base` conflicts on."""

    missing: list[Missing] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def conflicts(repo: GitCommands, base: str, stable: str) -> list[str]:
    """The files merging `stable` into `base` conflicts on; empty when it merges cleanly or this git cannot tell without a working tree."""
    merged = repo.attempt(
        ["merge-tree", "--write-tree", "--name-only", "--no-messages", base, stable]
    )

    if merged.returncode != 1:
        return []

    return [line for line in merged.stdout.splitlines()[1:] if line.strip()]


def survey_through(
    reader: ReadsRepository, repo: str, url: str, base: str, stable: str
) -> Survey:
    """`behind` and `conflicts` for a repository known through its host: nothing when the compare lists no commit; otherwise answered on one blobless clone of both branches."""
    if not listed(reader, repo, base, stable):
        return Survey()

    with tempfile.TemporaryDirectory(prefix="ap-behind-") as tmp:
        clone = Repository.clone(url, Path(tmp) / "repo", branch=base, blobless=True)
        clone.run(
            [
                "fetch",
                "--quiet",
                "--no-tags",
                "origin",
                f"+refs/heads/{stable}:refs/remotes/origin/{stable}",
            ]
        )
        refs = (f"origin/{base}", f"origin/{stable}")
        missing = behind(clone, *refs)

        return Survey(missing, conflicts(clone, *refs) if missing else [])


def behind_through(
    reader: ReadsRepository, repo: str, url: str, base: str, stable: str
) -> list[Missing]:
    """`behind` for a repository known through its host, on a blobless clone only when the compare lists a commit."""
    return survey_through(reader, repo, url, base, stable).missing


def refusal(base: str, stable: str, missing: list[Missing], pending: str = "") -> str:
    lines = [
        f"{base} is missing {len(missing)} commit(s) of {stable}; a release from {base} would undo them:",
        *(f"  - {m.sha[:7]} {m.subject}" for m in missing[:SHOWN]),
    ]

    if len(missing) > SHOWN:
        lines.append(f"  - … and {len(missing) - SHOWN} more")

    lines.append(
        pending
        or f"Merge {stable} into {base} first: the app's Sync develop action, the branches_sync MCP tool, or a {rules.SYNC_KIND}/{rules.SYNC_PREFIX}{stable}-… pull request from {stable} into {base}."
    )

    return "\n".join(lines)


def guard(repo: GitCommands, base: str, stable: str, refs: tuple[str, str]) -> None:
    """Refuse a release from `base` when `stable` has commits it lacks; `refs` are the two refs compared."""
    missing = behind(repo, *refs)

    if missing:
        raise BehindError(base, stable, missing)


def _absorbed(repo: GitCommands, base: str, stable: str) -> bool | None:
    """Whether merging `stable` into `base` changes nothing; None when this git cannot merge without a working tree."""
    merged = repo.attempt(["merge-tree", "--write-tree", "--no-messages", base, stable])

    if merged.returncode not in (0, 1) or not merged.stdout.strip():
        return None

    tree = merged.stdout.split()[0]

    return merged.returncode == 0 and tree == repo.run(
        ["rev-parse", f"{base}^{{tree}}"]
    )


def _rows(repo: GitCommands, args: list[str]) -> list[tuple[str, str]]:
    out = repo.run(["log", "--reverse", "--format=%H%x1f%s", *args])

    return [
        (sha, subject)
        for sha, _, subject in (line.partition("\x1f") for line in out.splitlines())
        if sha
    ]


def _patch_ids(repo: GitCommands, args: list[str], by_commit: bool = False):
    log = repo.attempt(["log", "-p", "--format=commit %H", *args])

    if log.returncode != 0:
        return {} if by_commit else []

    ids = subprocess.run(
        resolve(["git", "patch-id", "--stable"]),
        input=log.stdout,
        cwd=repo.path,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env={**git_env(), "LC_ALL": "C"},
    ).stdout.split()
    pairs = list(zip(ids[1::2], ids[0::2], strict=False))

    return dict(pairs) if by_commit else [patch for _, patch in pairs]

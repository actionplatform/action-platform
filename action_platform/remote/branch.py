"""A branch the code host lets only the platform's GitHub App create: started here without a push, then created on the host by the platform with its own credentials."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from action_platform.core.flow.workflow import Branch, BranchError
from action_platform.core.wiring import wired
from action_platform.remote.client import Remote

HOSTED_KINDS = frozenset({"release"})


def hosted(kind: str, push: bool) -> bool:
    return push and kind in HOSTED_KINDS


def refused(kind: str) -> BranchError:
    return BranchError(
        f"{kind}/* branches are created on the code host only by the platform's GitHub App: "
        "a push with your own git credentials is refused (GH013 repository rule violations). "
        "Log in with `action-platform login <server>` so the platform creates it, "
        "or pass --no-push for a local-only branch"
    )


def start_through(
    remote: Remote,
    app_id: str,
    root: Path,
    kind: str,
    code: str,
    slug: str | None,
    from_ref: str | None = None,
    worktree: Path | bool | None = None,
) -> Branch:
    branch = wired.gitflow(root).start(
        kind, code, slug, push=False, from_ref=from_ref, worktree=worktree
    )
    remote.start_branch(app_id, kind, code, slug, push=True)
    repo = wired.gitflow(branch.path or root).repo
    repo.fetch(tags=False)
    repo.run(["branch", f"--set-upstream-to=origin/{branch.name}", branch.name])

    return replace(branch, pushed=True)

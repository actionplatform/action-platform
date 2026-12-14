"""A local branch pushed through the hosted platform: audited here, bundled with only the commits origin lacks, then checked and pushed by the platform with its own credentials as a job the caller is the author of."""

from __future__ import annotations

import tempfile
from pathlib import Path

from action_platform.core.wiring import wired
from action_platform.remote.client import Remote
from action_platform.remote.schemas import BranchPushed, JobQueued


def push_through(
    remote: Remote,
    app_id: str,
    root: Path,
    pull_request: bool = False,
    title: str | None = None,
    body: str | None = None,
    draft: bool = False,
    session_id: str | None = None,
) -> BranchPushed | JobQueued:
    with tempfile.TemporaryDirectory(prefix="ap-push-") as tmp:
        path = Path(tmp) / "push.bundle"
        pushed = wired.gitflow(root).bundle(path)

        return remote.push_branch(
            app_id,
            pushed.branch,
            path.read_bytes(),
            pull_request=pull_request,
            title=title,
            body=body,
            draft=draft,
            **({"session_id": session_id} if session_id else {}),
        )

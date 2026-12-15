"""Where a local checkout stands in the flow, read from git, and the tools that move it on."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import stages
from action_platform.core.wiring import wired
from action_platform.mcp import catalog, schemas
from action_platform.mcp.annotations import READ_ONLY, tool
from action_platform.mcp.params import ProjectDir

PLATFORM = (
    "pull_requests",
    "releases",
    "deployments",
    "readiness",
    "freezes",
    "approvals",
)


def register(mcp: Any) -> None:
    @tool(mcp, annotations=READ_ONLY)
    def next_actions(project: ProjectDir = None) -> schemas.NextActions:
        """Where the checkout stands in the flow (issue, branch, pull request, release, readiness, deploy) and the tools to call next, each with a reason. Reads git only: the branch, whether it has changes and its commits past its base. What the platform knows (pull requests, releases, deployments, freezes, approvals) is named under `unknown`; the remote server reads it. Never writes."""
        root = Path(project).resolve() if project else Path.cwd()
        flow = wired.gitflow(root)
        unknown = list(PLATFORM)

        try:
            branch = flow.repo.branch
            default = flow.repo.default_branch()
            clean = flow.repo.is_clean()
            working = bool(default) and branch != default
            ahead = flow.audit().checked_commits if working else None
        except (subprocess.CalledProcessError, OSError) as e:
            raise ActionPlatformError(f"{root} is not a git checkout: {e}") from e

        if default is None:
            unknown.append("default_branch")

        facts = stages.Facts(
            branch=branch, default_branch=default, clean=clean, ahead=ahead
        )
        found = stages.assess(facts, {t.name for t in catalog.registered(mcp)})

        return schemas.NextActions(
            stage=found.stage.value,
            summary=found.summary,
            actions=[
                schemas.NextAction(tool=a.tool, reason=a.reason) for a in found.actions
            ],
            also=[s.value for s in found.also],
            facts={
                "branch": facts.branch,
                "default_branch": facts.default_branch,
                "clean": facts.clean,
                "ahead": facts.ahead,
            },
            unknown=unknown,
        )

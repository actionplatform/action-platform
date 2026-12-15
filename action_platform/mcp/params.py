"""The parameters a tool takes on the local and the hosted server alike: one name, one type, one description."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

ProjectDir = Annotated[
    str | None,
    Field(description="Project directory (a local checkout); default is the cwd"),
]
Stage = Annotated[
    str | None,
    Field(
        description="The scope to act on (scopes_list); default follows the branch: prod on main/master, dev elsewhere"
    ),
]
Reason = Annotated[
    str | None,
    Field(
        description="Why it ships now. The platform's approvers read it: a hotfix release deployed during a freeze needs one with dry_run=false, and it opens an approval request. deployments_create also needs it with skip_gates"
    ),
]
SkipGates = Annotated[
    list[str] | None,
    Field(
        description="Gates of the target's workflow to skip (names from `gates` in its [[deploy.targets]], e.g. integration), sent to the workflow as the skip_gates input; needs a reason, and on the platform project.manage (owner, admin or the project team's maintainer); recorded on the deployment"
    ),
]
DryRun = Annotated[bool, Field(description="true runs preflight only")]
ShipVersion = Annotated[
    str | None,
    Field(
        description="Release to ship (tag v<version>); default: the tag the checkout sits on. A deploy never ships an untagged tree"
    ),
]
RollbackVersion = Annotated[
    str | None,
    Field(
        description="The earlier release to put back, as releases_list shows it (v1.4.0, web/v1.4.0; a bare 1.4.0 means v1.4.0); default the newest one the target ran successfully in the scope before the current one"
    ),
]
Level = Annotated[str, Field(description="patch, minor, major or X.Y.Z")]
ReleaseDryRun = Annotated[
    bool, Field(description="true only computes the next version and changelog")
]
Component = Annotated[
    str | None,
    Field(
        description="A [components.<name>] of platform.toml, e.g. web (tag <component>/vX.Y.Z); default the repository"
    ),
]
BranchKind = Annotated[
    str,
    Field(
        description="feature, bugfix, hotfix, release, support, chore, docs, refactor, test, ci, perf"
    ),
]
BranchCode = Annotated[
    str,
    Field(description="Issue or ticket code: 42, PROJ-123, 1.4.0 for release"),
]
BranchSlug = Annotated[
    str | None,
    Field(description="Two or three words for the branch name; normalized"),
]
Base = Annotated[
    str | None, Field(description="Target branch; default from the git-flow rules")
]
Title = Annotated[
    str | None, Field(description="Pull request title; default from the commits")
]
Body = Annotated[
    str | None,
    Field(
        description="Pull request description in Markdown; on a pull request already open for the branch it replaces the current one, left out it keeps it"
    ),
]
Draft = Annotated[bool, Field(description="Open it as a draft")]
ScopeName = Annotated[str, Field(description="A scope name from scopes_list")]
RunNumber = Annotated[
    int | None,
    Field(description="The run's number from pipelines_runs; null reads the latest"),
]
LogStart = Annotated[
    int,
    Field(ge=0, description="Offset to read from; resume at the answer's next_start"),
]
LogNode = Annotated[
    str | None,
    Field(description="One stage or step of the run, from its stages"),
]
LogTail = Annotated[
    bool,
    Field(
        description="Read the end of the log instead of a window from `start`: what a finished run ended with"
    ),
]
LogLimit = Annotated[
    int | None,
    Field(
        ge=1,
        le=256 * 1024,
        description="At most this many bytes per answer; 64 KiB when null",
    ),
]
Limit = Annotated[int, Field(ge=1, le=100, description="How many, newest first")]

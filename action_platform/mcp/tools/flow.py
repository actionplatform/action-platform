"""Git-flow: start branches and audit what is on them."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, cast

from pydantic import Field

from action_platform.core.flow import gitflow
from action_platform.core.operations import operation
from action_platform.core.wiring import wired
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, READ_ONLY, WRITES_LOCAL, tool
from action_platform.mcp.params import (
    Base,
    Body,
    BranchCode,
    BranchKind,
    BranchSlug,
    Draft,
    ProjectDir,
    Title,
)


def _root(project: str | None) -> Path:
    return Path(project).resolve() if project else Path.cwd()


def worktree_of(value: bool | str | None, root: Path) -> Path | bool:
    """`true`/`false` (sent as booleans or as text) choose the default place; any other text is a path, relative to the project."""
    if isinstance(value, bool) or value is None:
        return bool(value)

    word = value.strip().lower()

    if word in ("true", "false"):
        return word == "true"

    path = Path(value).expanduser()

    return path if path.is_absolute() else root / path


def register_rules(mcp: Any) -> None:
    @tool(
        mcp,
        operation("branches", "rules"),
        annotations=READ_ONLY,
    )
    def gitflow_rules() -> schemas.GitflowRules:
        """The git-flow rules every project follows: branch kinds, their base and merge target, protected branches, commit format."""
        return cast(schemas.GitflowRules, gitflow.summary())


def register(mcp: Any) -> None:
    register_rules(mcp)

    @tool(
        mcp,
        operation("branches", "start"),
        annotations=REACHES_OUT,
    )
    def start_branch(
        kind: BranchKind,
        code: BranchCode,
        slug: BranchSlug = None,
        project: ProjectDir = None,
        push: Annotated[bool, Field(description="Push the new branch upstream")] = True,
        from_ref: Annotated[
            str | None,
            Field(
                description="Create the branch from this ref (the base or origin/<base>) without checking out the base"
            ),
        ] = None,
        worktree: Annotated[
            bool | str,
            Field(
                description="Create the branch in a new git worktree: true puts it at <checkout>/.worktrees/<kind>-<code>, a path puts it there"
            ),
        ] = False,
    ) -> schemas.LocalBranchStarted:
        """Start a git-flow branch: checkout the right base (develop or main), pull, create <kind>/<code>[-slug].

        Refuses a dirty working tree and an existing branch name. With push=true
        the branch is created on origin too. With from_ref the branch starts at
        that ref and the base is not checked out; with worktree it is created
        in a new worktree, from origin/<base> unless from_ref says otherwise, and
        the current checkout is left as it is. worktree=true refuses when
        .worktrees/ is not ignored by git. Pass the worktree's path as `project`
        to branches_audit, branches_push and pull_requests_open.
        """
        root = _root(project)
        branch = wired.gitflow(root).start(
            kind,
            code,
            slug,
            push=push,
            from_ref=from_ref,
            worktree=worktree_of(worktree, root),
        )

        return schemas.LocalBranchStarted(
            branch=branch.name,
            base=branch.base,
            pushed=branch.pushed,
            worktree=str(branch.path) if branch.path else None,
        )

    @tool(
        mcp,
        operation("worktrees", "remove", parent="branches"),
        annotations=WRITES_LOCAL,
    )
    def remove_worktree(
        worktree: Annotated[
            str, Field(description="Path of the worktree branches_start created")
        ],
        project: ProjectDir = None,
    ) -> schemas.LocalWorktreeRemoved:
        """Remove a worktree after its pull request is merged. Refuses one with uncommitted changes and the main checkout; the branch itself stays."""
        removed = wired.gitflow(_root(project)).remove_worktree(Path(worktree))

        return schemas.LocalWorktreeRemoved(
            path=str(removed.path), branch=removed.branch
        )

    @tool(
        mcp,
        operation("branches", "audit"),
        annotations=READ_ONLY,
    )
    def gitflow_audit(
        project: ProjectDir = None,
        since: Annotated[
            str | None,
            Field(
                description="Check commits after this ref; default is the merge base with develop/main"
            ),
        ] = None,
    ) -> schemas.GitflowReport:
        """Check the current branch name and its commits against git-flow and Conventional Commits.

        Returns every problem found; an empty list means the branch can be
        pushed and opened as a pull request. With a develop branch on origin,
        `behind` lists the commits of `stable` (main/master) develop lacks,
        from the last fetch. `hooks` lists installed git hooks that would fail
        (not executable, calling a missing script, interpreter gone); they do
        not fail the audit, and projects_hooks repairs them.
        """
        report = wired.gitflow(_root(project)).audit(since=since)

        return schemas.GitflowReport(
            branch=report.branch,
            ok=report.ok,
            checked_commits=report.checked_commits,
            problems=report.problems,
            stable=report.stable,
            behind=[{"sha": m.sha, "subject": m.subject} for m in report.behind],
            hooks=report.hooks,
        )

    @tool(
        mcp,
        operation("pull_requests", "propose"),
        annotations=READ_ONLY,
    )
    def propose_pull_request(
        project: ProjectDir = None,
        base: Base = None,
        title: Title = None,
    ) -> schemas.PullRequestPlan:
        """Compute the pull request for the current branch: target, title and a body grouped by commit type.

        Audits git-flow first and refuses a branch that does not pass. Nothing
        is opened; show the result and use pull_requests_open on approval.
        """
        proposal = wired.gitflow(_root(project)).propose(base=base, title=title)

        return schemas.PullRequestPlan(
            head=proposal.head,
            base=proposal.base,
            title=proposal.title,
            body=proposal.body,
            commits=proposal.commits,
        )

    @tool(
        mcp,
        operation("pull_requests", "open"),
        annotations=REACHES_OUT,
    )
    def open_pull_request(
        project: ProjectDir = None,
        base: Base = None,
        title: Title = None,
        body: Body = None,
        draft: Draft = False,
    ) -> schemas.LocalPullRequestOpened:
        """Open the pull request on the source host after the git-flow audit, pushing the branch's new commits first (never forced).

        When the branch already has an open pull request into the target,
        the new commits are pushed and that pull request is answered with
        existing=true and `pushed` counts the commits sent; `body` then
        replaces its description (updated=true).
        Confirm with the user before calling.
        """
        ref = wired.gitflow(_root(project)).open_pr(
            base=base, title=title, body=body, draft=draft
        )

        return schemas.LocalPullRequestOpened(
            number=ref.number,
            url=ref.url,
            existing=ref.existing,
            updated=ref.updated,
            pushed=ref.pushed,
        )

    @tool(
        mcp,
        operation("branches", "push"),
        annotations=REACHES_OUT,
    )
    def push_branch(project: ProjectDir = None) -> schemas.LocalBranchPushed:
        """Push the current branch after branches_audit passes: created on origin when missing, otherwise fast-forwarded with the new commits. Never forced, never to a protected branch. Confirm with the user before calling."""
        pushed = wired.gitflow(_root(project)).push()

        return schemas.LocalBranchPushed(
            branch=pushed.branch,
            created=pushed.created,
            commits=pushed.commits,
        )

    @tool(
        mcp,
        operation("projects", "hooks"),
        annotations=WRITES_LOCAL,
    )
    def install_hooks(project: ProjectDir = None) -> schemas.HooksInstalled:
        """Install the platform git hooks into .git/hooks so git-flow is enforced before commit and push. Re-run after upgrading the CLI."""
        report = wired.gitflow(_root(project)).install_hooks()

        return schemas.HooksInstalled(
            installed=report.installed,
            directory=str(report.directory) if report.directory else None,
            preserved=report.preserved,
            skipped=report.skipped,
        )

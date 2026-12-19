"""Git-flow on an app's clone: history, branches, releases and pull requests."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.core.wiring import wired
from action_platform.mcp import schemas
from action_platform.mcp.annotations import DESTRUCTIVE, REACHES_OUT, READ_ONLY, tool
from action_platform.mcp.params import (
    Base,
    Body,
    BranchCode,
    BranchKind,
    BranchSlug,
    Component,
    Draft,
    Level,
    ProjectDir,
    ReleaseDryRun,
    Title,
)
from action_platform.mcp.tools.remote.common import (
    AppId,
    OrgId,
    SessionId,
    app_in_project,
    in_session,
    org_of,
    organization_for,
)
from action_platform.mcp.tools.remote.pending import hide
from action_platform.remote import releases as lookup
from action_platform.remote.client import Remote
from action_platform.remote.push import push_through


def register(mcp: Any, remote: Remote) -> None:
    @tool(
        mcp,
        operation("branches", "audit"),
        annotations=READ_ONLY,
    )
    def gitflow_audit(
        id: AppId,
        project: ProjectDir = None,
    ) -> schemas.AuditedBranch:
        """Check a branch and its commits against git-flow and Conventional Commits. Without `project` it audits the platform's clone of the app, which holds only what reached the remote: commits made in a local checkout are not in it, so pass `project` to audit them. `checked` says which one was audited. With a develop branch, `behind` lists the commits of `stable` (main/master) develop lacks."""
        if project is None:
            return schemas.AuditedBranch(
                **remote.gitflow(id).model_dump(),
                checked="the platform's clone of the app; commits made in a local checkout are not in it: pass project to audit them",
            )

        local = wired.gitflow(Path(project).resolve()).audit()

        return schemas.AuditedBranch(
            branch=local.branch,
            ok=local.ok,
            checked_commits=local.checked_commits,
            problems=local.problems,
            stable=local.stable,
            behind=[
                schemas.MissingCommit(sha=m.sha, subject=m.subject)
                for m in local.behind
            ],
            hooks=local.hooks,
            checked=f"the local checkout at {Path(project).resolve()}",
        )

    @tool(
        mcp,
        operation("branches", "prompt"),
        annotations=READ_ONLY,
    )
    def gitflow_fix_prompt(id: AppId) -> str:
        """The Markdown brief that makes any coding agent fix a branch that fails branches_audit: which branch name and which commits break which rule, how to rename the branch (locally and on the remote, a pull request reopened from the new name) and reword the commits (interactive rebase, `--force-with-lease`, never on a protected branch), then the re-audit. Same data as the audit shown on the app page; paste it into any agent terminal or follow it yourself."""
        return remote.gitflow_fix_prompt(id)

    @tool(
        mcp,
        operation("apps", "commits"),
        annotations=READ_ONLY,
    )
    def app_commits(
        id: AppId,
        limit: Annotated[
            int, Field(description="How many commits, newest first; default 20")
        ] = 20,
    ) -> list[schemas.Commit]:
        """Recent commits: sha, subject, author, date."""
        return remote.commits(id, limit)

    @tool(
        mcp,
        operation("branches", "list"),
        annotations=READ_ONLY,
    )
    def app_branches(id: AppId) -> list[schemas.BranchRow]:
        """Remote branches, read from the code host, with their git-flow kind and any naming problem, the date of the last commit, the state of the branch's pull request (`pr_state`: open, merged, closed or none), whether the tip is that pull request's head (`tip_is_pr_head`) and the commits ahead of the default branch (`ahead`)."""
        project, app = app_in_project(remote, id)

        return remote.branches(project.id, app.id, org_of(project))

    @tool(mcp, operation("branches", "prune"), annotations=DESTRUCTIVE)
    def branches_prune(
        id: Annotated[
            str | None,
            Field(
                description="App id from apps_list; left out, every app of the organization"
            ),
        ] = None,
        dry_run: Annotated[
            bool,
            Field(
                description="true lists what would be deleted and why; false deletes it"
            ),
        ] = True,
        include_closed: Annotated[
            bool,
            Field(
                description="Also delete the branches of closed unmerged pull requests whose tip is the pull request head; they are listed first"
            ),
        ] = False,
        older_than_days: Annotated[
            int | None,
            Field(
                description="With include_closed, only closed branches whose last commit is at least this many days old"
            ),
        ] = None,
        organization: OrgId = None,
    ) -> schemas.Prune:
        """Delete the branches a merged pull request left behind: the pull request is merged and the branch tip is its head (or only platform bump commits). Never the default branch, a protected one, one a host rule stops being deleted, or one with an open pull request. Defaults to a dry run that lists each branch with why; call again with dry_run=false to delete (needs app.flow; audited in each app's jobs). With `id` it prunes one app, without it every app of the organization the caller may flow on; an app whose host cannot be read answers its `error` and the others go on."""
        if id is None:
            return remote.prune_branches(
                None,
                None,
                dry_run,
                include_closed,
                older_than_days,
                organization_for(remote, organization),
            )

        project, app = app_in_project(remote, id)

        return remote.prune_branches(
            project.id,
            app.id,
            dry_run,
            include_closed,
            older_than_days,
            org_of(project),
        )

    @tool(mcp, operation("apps", "tags"), annotations=READ_ONLY)
    def app_tags(id: AppId) -> list[str]:
        """The app's git tags, newest first; releases_list shows which are releases."""
        return remote.tags(id)

    @tool(mcp, operation("releases", "list"), annotations=READ_ONLY)
    def releases_list(id: AppId) -> list[schemas.ReleaseRow]:
        """Releases known from tags: version, tag, sha, date, whether it is a pre-release."""
        return remote.releases(id)

    @tool(mcp, operation("releases", "get"), annotations=READ_ONLY)
    def releases_get(
        id: AppId,
        version: Annotated[
            str,
            Field(
                description="The release as releases_list shows it: v1.4.0, web/v1.4.0; a bare 1.4.0 means v1.4.0"
            ),
        ],
    ) -> schemas.ReleaseRow:
        """One release of the app: version, tag, sha, date, whether it is a pre-release and whether it is the latest."""
        return lookup.find(remote.releases(id), version)

    @tool(mcp, operation("releases", "create"), annotations=REACHES_OUT)
    def releases_create(
        id: AppId,
        level: Level = "patch",
        dry_run: ReleaseDryRun = True,
        branch: Annotated[
            str | None,
            Field(
                description="Release from this branch instead of the app's default branch. main/master cut a stable version, anything else an rc"
            ),
        ] = None,
        component: Component = None,
    ) -> schemas.ReleasePreview | schemas.Pending:
        """Bump, changelog, tag and publish a release on the platform.

        Defaults to a dry run: show `next`, `branch`, `prerelease` and
        `steps`, then call again with dry_run=false. Stable versions come
        only from main/master; any other branch produces X.Y.Z-rc.N. On
        main, master or develop nothing is pushed to the branch: the bump is
        committed on release/X.Y.Z, a pull request is opened, its
        checks are awaited, the host merges it, and the merge commit is
        tagged and published; a branch whose rules need approving reviews is
        refused with the reason. A release runs on the platform's worker and
        is followed until it ends; one still running after 15 minutes
        (waiting on checks) answers with its `status`, and releases_list
        shows the release once it is tagged. When the app's approval policy
        holds releases, a release with dry_run=false answers at once with
        `approval` and `message` (waiting for approval: <id>): approvers only
        see its dry run, and the release runs once they approve it
        (deployments_approvals, deployments_decide); a new commit on the branch
        cancels the request.

        A deploy starts only when the platform dispatches the target's
        workflow (`workflow_dispatch`, inputs `version` and `registry`) on an
        existing release tag; a workflow triggered by `release: published` or
        `push: tags` starts a deploy by creating a release and breaks the
        rule.

        Promoting develop to a stable version is a pull request, not a
        release from develop: branches_checkout(branch='develop'),
        pull_requests_propose and pull_requests_open with base='master' (or
        main), pull_requests_merge, then releases_create(branch='master').
        The merge into main/master and the stable release queue the
        back-merge into develop; an rc release does not. A commit that
        already carries a tag of its series is refused with the code
        `already_released` and a `next_step` naming the call to make
        instead; a successful result carries `next_step` too when one
        follows.
        Needs app.release.
        """
        return hide(
            remote.release(id, level, dry_run, branch, component),
            "releases_list shows the release once it is tagged",
        )

    @tool(
        mcp,
        operation("branches", "start"),
        annotations=REACHES_OUT,
    )
    def start_branch(
        id: AppId,
        kind: BranchKind,
        code: BranchCode,
        slug: BranchSlug = None,
        session_id: SessionId = None,
    ) -> schemas.BranchStarted:
        """Start a git-flow branch on the app: right base, create <kind>/<code>[-slug], push it; the app is then checked out on it. A failure after the push still answers the branch with a `warning`; one before it says nothing was pushed. Needs app.flow."""
        return remote.start_branch(id, kind, code, slug, True, **in_session(session_id))

    @tool(
        mcp,
        operation("branches", "checkout"),
        annotations=REACHES_OUT,
    )
    def checkout_branch(
        id: AppId,
        branch: Annotated[
            str, Field(description="The remote branch to check the app out on")
        ],
    ) -> schemas.CheckedOut:
        """Check the app out on another branch of its remote. Refuses while there are uncommitted changes. pull_requests_propose and pull_requests_open act on the branch checked out here: check out develop to promote it into main/master. Needs app.flow."""
        return remote.checkout(id, branch)

    @tool(
        mcp,
        operation("pull_requests", "propose"),
        annotations=READ_ONLY,
    )
    def propose_pull_request(
        id: AppId,
        base: Base = None,
        title: Title = None,
    ) -> schemas.PullRequestPlan:
        """Compute the pull request for the clone's current branch: target, title, body, commits. Nothing is opened."""
        return remote.propose_pr(id, base, title)

    @tool(
        mcp,
        operation("pull_requests", "open"),
        annotations=REACHES_OUT,
    )
    def open_pull_request(
        id: AppId,
        base: Base = None,
        title: Title = None,
        body: Body = None,
        draft: Draft = False,
        session_id: SessionId = None,
    ) -> schemas.PullRequestOpened:
        """Open the pull request from the clone's current branch on the code host with the platform's credentials. Confirm with the user first. Checked out on develop (branches_checkout), it opens the promotion into main/master; merge it with pull_requests_merge, then cut the stable version with releases_create(branch='master'). Needs app.flow."""
        return remote.open_pr(id, base, title, body, draft, **in_session(session_id))

    @tool(
        mcp,
        operation("pull_requests", "merge"),
        annotations=REACHES_OUT,
    )
    def merge_pull_request(
        id: AppId,
        number: Annotated[int, Field(description="The pull request number")],
        dry_run: Annotated[
            bool,
            Field(description="true only checks the gates and names the method"),
        ] = True,
        session_id: SessionId = None,
    ) -> schemas.MergePreview | schemas.Pending | schemas.ApprovalHeld:
        """Merge a pull request on the code host with the platform's credentials.

        Gated: open, not a draft, CI green on its head, the reviews the base
        requires present, git-flow on its branches and commits. The method
        comes from the app's git-flow rules: merge for promotions (release,
        hotfix, develop), squash otherwise, each kind overridable in
        `[gitflow.merge]`. Needs app.release and the release scope, like a
        release. Defaults to a dry run that lists `problems`: show it, then
        call again with dry_run=false. The merge runs on the platform's worker and is followed until it ends.
        GitHub and GitLab only. When the approval policy holds merges to the
        default branch, a merge into main/master answers with `approval` and
        `message` (waiting for approval: <id>) and merges that head once
        approved (deployments_approvals, deployments_decide); a new commit on the pull
        request cancels the request.
        """
        return hide(
            remote.merge_pr(id, number, dry_run, **in_session(session_id)),
            "the pull request on the code host shows when it merged",
        )

    @tool(
        mcp,
        operation("branches", "sync"),
        annotations=REACHES_OUT,
    )
    def sync_develop(
        id: AppId,
        dry_run: Annotated[
            bool,
            Field(
                description="true only lists what develop lacks of main/master and the branch it would open"
            ),
        ] = True,
        organization: OrgId = None,
    ) -> schemas.SyncDevelopPreview | schemas.BackMergeOpened | schemas.Pending:
        """Bring the stable branch (main/master) back into develop; only that direction.

        Develop reaches main/master through a promotion pull request instead:
        branches_checkout(branch='develop'), pull_requests_open(base='master'),
        pull_requests_merge, then releases_create(branch='master').

        The dry run (default) lists the commits the code host's compare shows
        on the stable branch and not on develop (merge commits left out), the
        `chore/sync-<main>-<sha>` branch it would open and the back-merge
        already open, if any. With dry_run=false the platform starts that
        branch at the stable head and opens a pull request into develop; it
        decides on content and patch-id, so a squashed or cherry-picked hotfix
        counts as there. In the organization's auto mode the platform merges it
        once CI, reviews and git-flow pass; a conflict, a failed gate or manual
        mode leaves it open and pending with the reason. Needs app.release and
        the release scope. GitHub and GitLab only.
        """
        return hide(
            remote.sync_develop(id, dry_run, organization=organization),
            "branches_list shows the back-merge branch once it is open",
        )

    @tool(
        mcp,
        operation("branches", "issue"),
        annotations=REACHES_OUT,
    )
    def create_issue(
        id: AppId,
        title: Annotated[str, Field(description="Issue title")],
        body: Annotated[str, Field(description="Issue body in Markdown")] = "",
        labels: Annotated[
            list[str] | None, Field(description="Labels the repository already has")
        ] = None,
        session_id: SessionId = None,
    ) -> schemas.IssueCreated:
        """Open an issue on the app's GitHub or GitLab repository with the platform's credentials; needs app.flow. Its `number` is the `code` branches_start takes. Confirm the title and body with the user first."""
        return remote.create_issue(id, title, body, labels, **in_session(session_id))

    @tool(
        mcp,
        operation("branches", "push"),
        annotations=REACHES_OUT,
    )
    def push_branch(
        id: AppId,
        project: ProjectDir = None,
        pull_request: Annotated[
            bool,
            Field(
                description="Also open the pull request, or update the one already open for the branch"
            ),
        ] = False,
        title: Annotated[
            str | None, Field(description="Pull request title when one is opened")
        ] = None,
        body: Annotated[
            str | None,
            Field(
                description="Pull request description; on an open pull request it replaces the current one"
            ),
        ] = None,
        draft: Annotated[
            bool, Field(description="Open the pull request as a draft")
        ] = False,
        session_id: SessionId = None,
    ) -> schemas.BranchPushed | schemas.Pending:
        """Push the local checkout's current branch through the platform: for commits made on this machine, such as a regenerated lockfile.

        The branch must pass branches_audit here; its commits origin lacks
        travel as a git bundle, the platform checks git-flow on them again
        and pushes with its credentials (app.flow) as the author. Never forced, never to a protected branch. Commit
        with Conventional Commits first. Confirm with the user before calling.
        Needs app.flow.
        """
        root = Path(project).resolve() if project else Path.cwd()

        return hide(
            push_through(
                remote,
                id,
                root,
                pull_request,
                title,
                body,
                draft,
                **in_session(session_id),
            ),
            "branches_list shows the branch once it is pushed",
        )

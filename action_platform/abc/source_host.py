"""SourceHost ABC and the capability protocols a host may add to it.

Every host detects its remotes, tags, publishes releases and opens pull
requests. Creating and deleting repositories, listing releases and listing
pull requests vary by host: a host that offers one implements the matching
protocol, and callers ask with `isinstance` instead of catching an error.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime

    from action_platform.core.context import (
        ChangeText,
        CommitRow,
        Context,
        IssueRef,
        MergeRef,
        PRRef,
        PullRequestReview,
        PullRequestRow,
        PullRequestState,
        ReleaseRef,
        ReleaseRow,
        RepositoryRow,
        TagRow,
    )


class SourceHost(ABC):
    """SourceHost"""

    name: str
    repo: str
    token: str | None

    @abstractmethod
    def detect(self, remote_url: str) -> bool:
        """Return True if this provider handles remote_url."""

    @abstractmethod
    def create_tag(self, ctx: "Context", tag: str) -> None:
        """Create annotated tag on remote."""

    @abstractmethod
    def create_release(
        self,
        ctx: "Context",
        tag: str,
        notes: str,
        assets: list[Path] | None = None,
        draft: bool = False,
        prerelease: bool = False,
        name: str | None = None,
        latest: bool = True,
    ) -> "ReleaseRef":
        """Publish release on remote host. `name` titles it (the tag otherwise); `latest` says whether the host should mark it as the latest one."""

    @abstractmethod
    def open_pr(
        self,
        ctx: "Context",
        base: str,
        head: str,
        title: str,
        body: str,
        draft: bool = False,
    ) -> "PRRef":
        """Open pull/merge request."""


@runtime_checkable
class SupportsRepoCreation(Protocol):
    """A host that creates repositories."""

    def create_repository(
        self, repo: str, description: str = "", private: bool = False
    ) -> str:
        """Create the remote repository; return its clone URL."""


@runtime_checkable
class SupportsRepoDeletion(Protocol):
    """A host that deletes repositories."""

    def delete_repository(self, repo: str) -> None:
        """Delete the remote repository; a repository that is already gone is not an error."""


@runtime_checkable
class PublishesReleases(Protocol):
    """A host that lists the releases it publishes."""

    def releases(self, repo: str) -> "list[ReleaseRow]":
        """The releases the host publishes for `repo`, newest first."""


@runtime_checkable
class ListsPullRequests(Protocol):
    """A host that lists pull (merge) requests."""

    def pull_requests(
        self, repo: str, since: "datetime | None" = None
    ) -> "list[PullRequestRow]":
        """The pull (merge) requests of `repo`, most recently updated first; with `since`, the host may stop at the first one not updated since."""


@runtime_checkable
class ListsOpenPullRequests(Protocol):
    """A host that lists the open pull (merge) requests into one branch."""

    def open_pull_requests(self, repo: str, base: str) -> "list[PullRequestRow]":
        """The open pull (merge) requests of `repo` whose target is `base`."""


@runtime_checkable
class ReviewsPullRequests(Protocol):
    """A host that says when a pull (merge) request's first commit was written, when it was first reviewed and whether it was approved."""

    def pull_request_review(
        self, repo: str, number: int, author: str | None = None
    ) -> "PullRequestReview":
        """The review facts of pull request `number`; `author` is its author as the host names them, whose own reviews do not count."""


@runtime_checkable
class UpdatesPullRequests(Protocol):
    """A host that finds the open pull (merge) request of a branch and replaces its description."""

    def open_pull_request_for(self, repo: str, head: str, base: str) -> "PRRef | None":
        """The open pull request from `head` into `base`; None when there is none."""

    def update_pull_request(self, repo: str, number: int, body: str) -> None:
        """Replace the description of pull request `number`."""


@runtime_checkable
class FindsMergedPullRequests(Protocol):
    """A host that says whether a branch commit was already merged through a pull (merge) request."""

    def merged_pull_request_for(
        self, repo: str, head: str, base: str, sha: str
    ) -> "PRRef | None":
        """The merged pull request from `head` into `base` whose head commit is `sha`; None when there is none."""


@runtime_checkable
class MergesPullRequests(Protocol):
    """A host that reports a pull (merge) request's CI and reviews and merges it."""

    def pull_request(self, repo: str, number: int) -> "PullRequestState":
        """Pull request `number`: its branches, head commit, draft flag, CI on the head and review verdict."""

    def merge_pull_request(
        self, repo: str, number: int, method: str, sha: str
    ) -> "MergeRef":
        """Merge `number` with `method` (merge, squash or rebase) only while its head is still `sha`."""


@runtime_checkable
class CreatesIssues(Protocol):
    """A host whose repositories have an issue tracker the platform can write to."""

    def create_issue(
        self, repo: str, title: str, body: str, labels: list[str] | None = None
    ) -> "IssueRef":
        """Open an issue on `repo`; its number is the code a git-flow branch takes."""


@runtime_checkable
class LabelsPullRequests(Protocol):
    """A host that puts a label on a pull (merge) request, creating the label when the repository has none by that name."""

    def label_pull_request(
        self,
        repo: str,
        number: int,
        label: str,
        color: str = "",
        description: str = "",
    ) -> bool:
        """Label pull request `number` with `label`; False when the token may not create or apply it."""


@runtime_checkable
class ReadiesPullRequests(Protocol):
    """A host that turns a draft pull (merge) request into one ready for review."""

    def mark_ready(self, repo: str, number: int) -> None:
        """Mark draft pull request `number` ready for review; one already ready stays so."""


@runtime_checkable
class DescribesChanges(Protocol):
    """A host that describes a pull (merge) request and an issue by number, and reads and replaces the body of a published release."""

    def change_request(self, repo: str, number: int) -> "ChangeText | None":
        """Pull (merge) request `number`: title, body and page; None when there is none."""

    def issue(self, repo: str, number: int) -> "ChangeText | None":
        """Issue `number`: title, body and page; None when there is none."""

    def release_of(self, repo: str, tag: str) -> "ReleaseRow | None":
        """The release published for `tag`; None when the tag has none."""

    def update_release(self, repo: str, tag: str, body: str) -> None:
        """Replace the body of the release published for `tag`."""


@runtime_checkable
class ListsChangedFiles(Protocol):
    """A host that names the files two commits differ by."""

    def changed_files(self, repo: str, base: str, head: str) -> list[str] | None:
        """The paths `head` changes against `base`; None when the host cannot give the whole list."""


@runtime_checkable
class ReadsRepository(Protocol):
    """A host that answers what a clone would: commits and files at a ref."""

    def commits(
        self, repo: str, ref: str, limit: int = 50, path: str | None = None
    ) -> "list[CommitRow]":
        """The last `limit` commits reachable from `ref`, newest first; with `path`, only those that touch it."""

    def compare(self, repo: str, base: str, head: str) -> "list[CommitRow]":
        """The commits on `head` that `base` does not have, newest first."""

    def file(self, repo: str, ref: str, path: str) -> str | None:
        """The text of `path` at `ref`; None when it is not there."""

    def listing(self, repo: str, ref: str, path: str) -> list[str]:
        """The paths of the files directly in the directory `path` at `ref`; empty when it is not there."""

    def tags(self, repo: str) -> "list[TagRow]":
        """Every tag, newest first."""


@runtime_checkable
class DescribesRepository(Protocol):
    """A host that names a repository as it is now, after a rename or a transfer."""

    def repository(self, repo: str) -> "RepositoryRow | None":
        """The current full name, clone url and default branch of `repo`; None when the host does not know it."""


@runtime_checkable
class ReadsTree(Protocol):
    """A host that answers the whole tree of a ref in one request, and its files as one archive."""

    def tree(self, repo: str, ref: str) -> list[str] | None:
        """Every file path at `ref`; None when the host cuts the list short."""

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        """The files at `ref`, extracted into the empty directory `dest`."""


@runtime_checkable
class WritesRepository(Protocol):
    """A host that commits files and tags commits of its repository through its API, without a clone."""

    def commit_files(
        self,
        branch: str,
        parent: str,
        message: str,
        files: dict[str, str],
        added: frozenset[str] = frozenset(),
        create: bool = False,
    ) -> str:
        """Commit `files` (path → text; `added` are new) on top of `parent` as the new head of `branch`, created when `create`; the new commit's sha. `BranchProtected` when the host refuses the branch."""

    def tag_commit(self, tag: str, sha: str, message: str) -> None:
        """An annotated tag `tag` on the commit `sha`."""


@runtime_checkable
class CreatesBranches(Protocol):
    """A host that starts a branch at a commit through its API."""

    def create_branch(self, branch: str, sha: str) -> bool:
        """Start `branch` at `sha`; False when `branch` already exists, which is left as it is."""


@runtime_checkable
class DeletesMergedHeads(Protocol):
    """A host that can delete a pull request's head branch once it is merged, and be told not to."""

    def deletes_merged_heads(self) -> bool:
        """Whether the host deletes the head branch of a merged pull request."""

    def keep_merged_heads(self) -> None:
        """Stop the host deleting the head branch of a merged pull request."""

    def blocks_deletion(self, branch: str) -> bool:
        """Whether a rule of the host stops `branch` being deleted."""


@runtime_checkable
class DeletesBranches(Protocol):
    """A host that deletes a branch of its repository."""

    def delete_branch(self, branch: str) -> None:
        """Delete `branch` on the host; one that is already gone is not an error."""


@runtime_checkable
class LandsPullRequests(Protocol):
    """A host that says what its branch rules ask of a merge and deletes the branch a merged pull request leaves; with `MergesPullRequests` it lands a release."""

    def merge_rules(self, branch: str) -> list[str]:
        """What the rules of `branch` ask of a merge that the platform cannot give alone, such as approving reviews; empty when it can merge."""

    def delete_branch(self, branch: str) -> None:
        """Delete `branch` on the host."""

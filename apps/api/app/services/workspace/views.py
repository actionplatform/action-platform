"""An app's release, or the head of its branch, read without its clone: the ref resolved with `git ls-remote`, the files through the code host's API when it answers trees, a shallow clone of the ref otherwise."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from action_platform.abc.repo_view import RepoView
from action_platform.abc.source_host import ReadsTree
from action_platform.core.flow.hosted.remote import RemoteRefs
from action_platform.core.flow.local.git import check_ref
from action_platform.core.remote_view import CloneView, HostView
from app.core.errors import Gone
from app.core.shared.urls import GitUrl
from app.repositories.workspace.registry import Entry, Registry
from app.schemas import SourceCredentials
from app.services.workspace.host import host_reader, host_refs


class ReleaseFiles:
    def __init__(
        self, registry: Registry, credentials: SourceCredentials | None = None
    ) -> None:
        self.registry = registry
        self.credentials = credentials

    @contextmanager
    def at_tag(self, id: str, version: str) -> Iterator[RepoView]:
        """The files of the release `version` names, as the remote has its tag now; whatever the view put on disk is gone when the block ends."""
        entry = self.registry.get(id)

        if not entry.url:
            raise Gone(f"{entry.name} has no remote to read")

        tags = host_refs(entry.url, self.credentials).tags
        names = dict.fromkeys(
            check_ref(n) for n in (version, f"v{version.lstrip('v')}")
        )
        found = next((n for n in names if n in tags), None)

        if found is None:
            raise Gone(f"{entry.name} has no release {version} on its remote")

        view = self.view(entry.url, found, tags[found])

        try:
            yield view
        finally:
            view.close()

    @contextmanager
    def at_head(self, id: str) -> Iterator[RepoView]:
        """The files at the head of the branch the app is on, as the remote has it now; gone when the block ends."""
        entry = self.registry.get(id)
        refs = self._refs(entry)
        branch = self._branch(entry, refs)
        view = self.view(entry.url, branch, refs.branches[branch])

        try:
            yield view
        finally:
            view.close()

    def head_release(self, id: str) -> str | None:
        """The tag of the release the head of the app's branch sits on, as the remote has it now; None when that commit is no release."""
        entry = self.registry.get(id)
        refs = self._refs(entry)
        head = refs.branches[self._branch(entry, refs)]
        tags = sorted(name for name, sha in refs.tags.items() if sha == head)

        return tags[-1] if tags else None

    def _refs(self, entry: Entry) -> RemoteRefs:
        if not entry.url:
            raise Gone(f"{entry.name} has no remote to read")

        return host_refs(entry.url, self.credentials)

    @staticmethod
    def _branch(entry: Entry, refs: RemoteRefs) -> str:
        for name in (entry.checked_out, refs.default_branch, entry.default_branch):
            if name and name in refs.branches:
                return name

        raise Gone(f"{entry.name} has no branch {entry.checked_out} on its remote")

    def view(self, url: str, tag: str, sha: str) -> RepoView:
        repo = GitUrl(url).path
        reader = host_reader(self.credentials, repo) if repo else None

        if repo and isinstance(reader, ReadsTree):
            return HostView(reader, repo, tag, at=sha)

        return CloneView(url, tag)

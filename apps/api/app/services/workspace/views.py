"""An app's release read without its clone: the tag resolved with `git ls-remote`, the files through the code host's API when it answers trees, a shallow clone of the tag otherwise."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from action_platform.abc.repo_view import RepoView
from action_platform.abc.source_host import ReadsTree
from action_platform.core.flow.local.git import check_ref
from action_platform.core.remote_view import CloneView, HostView
from app.core.errors import Gone
from app.core.shared.urls import GitUrl
from app.repositories.workspace.registry import Registry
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

    def view(self, url: str, tag: str, sha: str) -> RepoView:
        repo = GitUrl(url).path
        reader = host_reader(self.credentials, repo) if repo else None

        if repo and isinstance(reader, ReadsTree):
            return HostView(reader, repo, tag, at=sha)

        return CloneView(url, tag)

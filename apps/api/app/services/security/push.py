"""A scan after a push: queued when the tracked branch moved over a dependency file, or when the host cannot say what moved."""

from __future__ import annotations

import logging
from typing import Any

from action_platform.abc.source_host import ListsChangedFiles
from action_platform.core import rest
from action_platform.core.exception import ProviderError
from action_platform.core.vulnerabilities.lockfiles import tracked
from app.core.db.models import App
from app.core.shared.urls import GitUrl
from app.repositories.workspace.snapshots import SnapshotStore
from app.schemas import SourceCredentials
from app.services.jobs.queue import SCHEDULED
from app.services.security.sweep import queue_scans
from app.services.workspace.host import host_reader

log = logging.getLogger(__name__)

Head = tuple[str, str]


def head_of(snapshot: tuple[dict, Any] | None) -> Head | None:
    """The branch the snapshot was taken on and its newest commit."""
    if snapshot is None:
        return None

    data = snapshot[0]
    commits = data.get("commits") or []
    branch = (data.get("detail") or {}).get("branch")

    if not commits or not branch:
        return None

    return str(branch), str(commits[0]["sha"])


class PushScan:
    def __init__(self, registry: Any, queue: Any) -> None:
        self.registry = registry
        self.queue = queue
        self.snapshots = SnapshotStore(registry.store.database)

    def head(self, registry_id: str) -> Head | None:
        return head_of(self.snapshots.get(registry_id))

    def after_sync(
        self,
        organization_id: str,
        app: App,
        before: Head | None,
        credentials: SourceCredentials | None,
    ) -> str | None:
        """The id of the scan queued for `app`; None when the head did not move or only code did."""
        after = self.head(app.registry_id)

        if after is None or after == before:
            return None

        if self._dependencies_changed(app, before, after, credentials) is False:
            return None

        return queue_scans(self.queue, organization_id, [app], priority=SCHEDULED)[0]

    def _dependencies_changed(
        self,
        app: App,
        before: Head | None,
        after: Head,
        credentials: SourceCredentials | None,
    ) -> bool | None:
        if before is None or before[0] != after[0]:
            return None

        url = self.registry.get(app.registry_id).url
        repo = GitUrl(url).repo if url else ""
        reader = host_reader(credentials, repo)

        if not isinstance(reader, ListsChangedFiles):
            return None

        try:
            files = reader.changed_files(repo, before[1], after[1])
        except (ProviderError, rest.RateLimited):
            log.warning("changed files of %s unavailable", app.id, exc_info=True)

            return None

        return None if files is None else any(tracked(p) for p in files)

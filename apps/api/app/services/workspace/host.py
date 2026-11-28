"""An app's repository read from its code host instead of a clone: the host's API for files, commits and tags, git ls-remote for refs."""

from __future__ import annotations

from typing import Optional

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.exception import ConfigError
from action_platform.core.flow.remote import RemoteRefs, remote_refs
from action_platform.providers.source import build_source_host
from app.schemas import SourceCredentials
from app.services.workspace import git_auth as auth


def host_reader(
    credentials: Optional[SourceCredentials], repo: str
) -> Optional[ReadsRepository]:
    """The host behind `credentials` when it reads `repo` without a clone; None when it cannot."""
    if credentials is None or not credentials.kind or not repo:
        return None

    try:
        source = build_source_host(
            credentials.kind,
            repo,
            base_url=credentials.base_url,
            token=credentials.token,
            username=credentials.username,
        )
    except ConfigError:
        return None

    return source if isinstance(source, ReadsRepository) else None


def host_refs(url: str, credentials: Optional[SourceCredentials]) -> RemoteRefs:
    """The branches, tags and default branch of the remote at `url`, asked with `credentials`."""
    with auth.git_auth(credentials):
        return remote_refs(url)

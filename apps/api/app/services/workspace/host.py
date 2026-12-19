"""An app's repository read from its code host instead of a clone: the host's API for files, commits and tags, git ls-remote for refs."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.exception import ConfigError
from action_platform.core.flow.hosted.remote import RemoteRefs, remote_refs
from action_platform.providers.source import build_source_host
from app.schemas import SourceCredentials
from app.services.workspace import git_auth as auth


class RepositoryName(Protocol):
    full_name: str
    clone_url: str
    default_branch: str


@runtime_checkable
class NamesRepository(Protocol):
    def repository(self, repo: str) -> RepositoryName | None: ...


def _source(credentials: SourceCredentials | None, repo: str | None) -> object | None:
    if credentials is None or not credentials.kind or not repo:
        return None

    try:
        return build_source_host(
            credentials.kind,
            repo,
            base_url=credentials.base_url,
            token=credentials.token,
            username=credentials.username,
        )
    except ConfigError:
        return None


def host_reader(
    credentials: SourceCredentials | None, repo: str | None
) -> ReadsRepository | None:
    """The host behind `credentials` when it reads `repo` without a clone; None when it cannot."""
    source = _source(credentials, repo)

    return source if isinstance(source, ReadsRepository) else None


def host_repository(
    credentials: SourceCredentials | None, repo: str | None
) -> RepositoryName | None:
    """`repo` as the host behind `credentials` names it now; None when that host does not say."""
    source = _source(credentials, repo)

    if repo is None or not isinstance(source, NamesRepository):
        return None

    return source.repository(repo)


def host_refs(url: str, credentials: SourceCredentials | None) -> RemoteRefs:
    """The branches, tags and default branch of the remote at `url`, asked with `credentials`."""
    with auth.git_auth(credentials):
        return remote_refs(url)

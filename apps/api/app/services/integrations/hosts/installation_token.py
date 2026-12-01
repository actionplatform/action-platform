"""The organization's GitHub App standing in for a github.com connection on one repository, so GitHub records the platform, not a person, as the actor of the branches, tags and merges it writes.

An installation token lives an hour; one is handed out again only while it is minutes old, so a release that waits on CI still holds a token for most of that hour."""

from __future__ import annotations

import logging
import threading
import time

from action_platform.core.exception import ActionPlatformError
from app.core.shared.credentials import Credentials
from app.core.shared.urls import GitUrl
from app.repositories.integrations import OAuthAppsReads
from app.services.integrations.hosts.github_app import GithubApp
from app.services.integrations.hosts.github_permissions import missing

GITHUB = "github.com"
WRITES = {"contents": "write", "pull_requests": "write"}
FRESH = 300.0
log = logging.getLogger(__name__)
_minted: dict[tuple[str, str], tuple[float, str | None]] = {}
_lock = threading.Lock()


def as_github_app(
    reads: OAuthAppsReads,
    organization_id: str,
    creds: Credentials | None,
    url: str | None,
) -> Credentials | None:
    """An installation token for the repository at `url` when `creds` is a github.com connection and the organization's GitHub App is installed there with `WRITES`; `creds` otherwise."""
    if creds is None or creds.kind != "github":
        return creds

    origin = creds.origin
    repo = GitUrl(url).repo if url else None
    key = reads.app_key(organization_id, "github")

    if origin is None or origin.host != GITHUB or not repo or key is None:
        return creds

    token = installation_token(GithubApp.of(key), repo)

    if token is None:
        return creds

    return Credentials("github", token, None, creds.base_url, creds.owner)


def installation_token(github: GithubApp, repo: str) -> str | None:
    """A token of `github` for `repo` minted in the last `FRESH` seconds, else a new one; None when the app is not installed there with `WRITES` or GitHub issues none."""
    held = (github.app_id, repo)

    with _lock:
        found = _minted.get(held)

    if found is not None and time.monotonic() - found[0] < FRESH:
        return found[1]

    try:
        token = _mint(github, repo)
    except ActionPlatformError as e:
        log.warning(
            "no installation token of the GitHub App %s for %s: %s",
            github.name,
            repo,
            e,
        )

        return None

    with _lock:
        _minted[held] = (time.monotonic(), token)

    return token


def forget() -> None:
    with _lock:
        _minted.clear()


def _mint(github: GithubApp, repo: str) -> str | None:
    installation = github.installation(repo)

    if installation is None:
        log.info("the GitHub App %s is not installed on %s", github.name, repo)

        return None

    lacking = missing(installation.permissions, WRITES)

    if lacking:
        log.warning(
            "the GitHub App %s on %s lacks %s; writing with the connection's token",
            github.name,
            repo,
            ", ".join(f"{name}: {level}" for name, level in lacking),
        )

        return None

    return github.token(repo, installation)

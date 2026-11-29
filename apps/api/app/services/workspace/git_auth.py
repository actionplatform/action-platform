"""Source-host credentials handed to the API per request by the web app.

Nothing is stored here: the web app keeps them (encrypted, per
organization) and sends them with the calls that need them — push,
release, pull request. While such a call runs, git authenticates with the
same token through a credential helper injected via the environment.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from action_platform.core.config import Config
from action_platform.core.flow.local import git
from action_platform.providers.source import build_source_host
from app.core.shared.credentials import connection_origin
from app.schemas.common import SourceCredentials

GIT_USERNAMES = {
    "github": "x-access-token",
    "gitlab": "oauth2",
    "bitbucket": "x-token-auth",
}
CREDENTIALS: ContextVar[SourceCredentials | None] = ContextVar(
    "ap_source_credentials", default=None
)
Resolver = Callable[[str], SourceCredentials | None]
RESOLVERS: list[Resolver] = []
HELPER = '!f() { printf \'username=%s\\npassword=%s\\n\' "$AP_GIT_USER" "$AP_GIT_TOKEN"; }; f'


def apply(config: Config, creds: SourceCredentials | None) -> Config:
    """Rebuild config.source_host with the request's token instead of the environment's."""
    if creds is None or config.source_host is None or not creds.token:
        return config

    config.source_host = build_source_host(
        creds.kind,
        config.source_host.repo,
        base_url=creds.base_url,
        token=creds.token,
        username=creds.username,
    )

    return config


def current() -> SourceCredentials | None:
    """The credentials of the innermost `git_auth` block this code runs in."""
    return CREDENTIALS.get()


@contextmanager
def git_auth(creds: SourceCredentials | None) -> Iterator[None]:
    """Make every git subprocess in this block authenticate with `creds`.

    The credentials live in a context variable read by `git.git_env()`, so
    they follow this request only — concurrent requests on other threads or
    tasks never see them — and reach git through GIT_CONFIG_{COUNT,KEY,VALUE}
    (git ≥ 2.31) as a credential helper that answers from two variables, so
    the token never lands in .git/config, on a command line, or in the
    process environment. The helper is bound to the connection's origin
    (`connection_origin`): git never hands the token to another scheme, host
    or port, and a connection without a usable origin gets no helper at all.
    """
    if creds is None:
        yield
        return

    held = CREDENTIALS.set(creds)

    env: dict[str, str] = {}
    origin = connection_origin(creds.kind, creds.base_url) if creds.token else None

    if creds.token and origin is not None:
        username = creds.username or GIT_USERNAMES.get(creds.kind or "", "git")
        env.update(
            AP_GIT_USER=username,
            AP_GIT_TOKEN=creds.token,
            **git.credential_helper(origin, HELPER),
        )

    if creds.author_name and creds.author_email:
        env.update(
            GIT_AUTHOR_NAME=creds.author_name,
            GIT_AUTHOR_EMAIL=creds.author_email,
            GIT_COMMITTER_NAME=creds.author_name,
            GIT_COMMITTER_EMAIL=creds.author_email,
        )

    token = git.AUTH_ENV.set(env)
    scope = git.AUTH_ORIGIN.set(origin)

    try:
        yield
    finally:
        git.AUTH_ORIGIN.reset(scope)
        git.AUTH_ENV.reset(token)
        CREDENTIALS.reset(held)


def use_resolver(resolver: Resolver | None) -> None:
    """The lookup `for_entry` falls back on: a registry entry's id to its app's source-host credentials."""
    RESOLVERS.clear()

    if resolver is not None:
        RESOLVERS.append(resolver)


@contextmanager
def for_entry(registry_id: str) -> Iterator[None]:
    """Run git under the credentials of the enclosing `git_auth` block, else under those of the app the registry entry belongs to."""
    if current() is not None or not RESOLVERS:
        yield
        return

    with git_auth(RESOLVERS[0](registry_id)):
        yield

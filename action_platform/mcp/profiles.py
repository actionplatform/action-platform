"""One remote MCP server over several profiles: every tool takes `profile` and acts with that profile's server and token."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from contextvars import ContextVar
from typing import Annotated, Any

from pydantic import BaseModel, Field

from action_platform.core import home
from action_platform.core.exception import ActionPlatformError
from action_platform.mcp import schemas
from action_platform.mcp.annotations import ToolError
from action_platform.remote import credentials
from action_platform.remote.client import Remote

ACTIVE: ContextVar[str | None] = ContextVar("action_platform_profile", default=None)


class ProfileRow(BaseModel):
    name: str
    server: str | None = None
    logged_in: bool
    default: bool


class WhoAmIProfiles(schemas.WhoAmI):
    profile: str
    profiles: list[ProfileRow]


def names(given: list[str] | None, env: str | None) -> list[str]:
    """The profiles from `--profile` (or, without one, the comma-separated AP_MCP_PROFILES), validated, in order, each once."""
    raw = given or (env or "").split(",")
    seen: list[str] = []

    for name in (n.strip() for n in raw):
        if name and home.profile(name) not in seen:
            seen.append(name)

    return seen


class Profiles:
    """The profiles one server serves; the first is the default."""

    def __init__(self, names: list[str]) -> None:
        self.names = list(names)
        self.default = self.names[0]

    def check(self, name: str) -> str:
        if name not in self.names:
            raise ActionPlatformError(
                f"no profile {name!r}: use one of {', '.join(self.names)}"
            )

        return name

    def remote(self, name: str) -> Remote:
        creds = credentials.load(self.check(name))

        if creds is None:
            raise ActionPlatformError(
                f"profile {name!r} is not logged in: run "
                f"`action-platform --profile {name} login https://<your-platform>`"
            )

        return Remote(creds.server, creds.token)

    def summary(self) -> str:
        return ", ".join(
            f"{r.name} ({r.server if r.logged_in else 'not logged in'})"
            for r in self.rows()
        )

    def rows(self) -> list[ProfileRow]:
        rows = []

        for name in self.names:
            creds = credentials.load(name)
            rows.append(
                ProfileRow(
                    name=name,
                    server=creds.server.rstrip("/") if creds else None,
                    logged_in=creds is not None,
                    default=name == self.default,
                )
            )

        return rows


class ProfiledRemote:
    """Stands in for `Remote` in the tools: each attribute is read from the Remote of the profile the current call selected."""

    def __init__(self, profiles: Profiles) -> None:
        object.__setattr__(self, "profiles", profiles)
        object.__setattr__(self, "client", None)

    def current(self) -> Remote:
        remote = self.profiles.remote(ACTIVE.get() or self.profiles.default)

        if self.client:
            remote.client = self.client

        return remote

    def __getattr__(self, name: str) -> Any:
        return getattr(self.current(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name != "client":
            raise AttributeError(name)

        object.__setattr__(self, name, value)


Profile = Annotated[
    str | None,
    Field(
        description="Which configured profile (platform) to act on; default is the first one the server was started with (see whoami)"
    ),
]


class ProfiledServer:
    """Wraps the MCP server the remote tools register on, so every tool gains the `profile` argument."""

    def __init__(self, mcp: Any, profiles: Profiles) -> None:
        self.mcp = mcp
        self.profiles = profiles

    def __getattr__(self, name: str) -> Any:
        return getattr(self.mcp, name)

    def tool(self, **options: Any) -> Callable:
        def decorate(fn: Callable) -> Callable:
            return self.mcp.tool(**options)(self.select(fn))

        return decorate

    def select(self, fn: Callable) -> Callable:
        signature = inspect.signature(fn, eval_str=True)
        whoami = fn.__name__ == "whoami"

        @functools.wraps(fn)
        def selected(*args: Any, profile: str | None = None, **kwargs: Any) -> Any:
            try:
                name = self.profiles.check(profile or self.profiles.default)
            except ActionPlatformError as e:
                raise ToolError(str(e)) from e

            token = ACTIVE.set(name)

            try:
                result = fn(*args, **kwargs)
            except ToolError as e:
                if not whoami:
                    raise

                raise ToolError(f"{e}; profiles: {self.profiles.summary()}") from e
            finally:
                ACTIVE.reset(token)

            if whoami:
                return {
                    **result,
                    "profile": name,
                    "profiles": [r.model_dump() for r in self.profiles.rows()],
                }

            return result

        parameter = inspect.Parameter(
            "profile", inspect.Parameter.KEYWORD_ONLY, default=None, annotation=Profile
        )
        selected.__signature__ = signature.replace(
            parameters=[*signature.parameters.values(), parameter],
            return_annotation=WhoAmIProfiles if whoami else signature.return_annotation,
        )

        return selected

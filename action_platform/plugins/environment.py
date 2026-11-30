"""What a plugin may read from the process it runs in. On a machine the CLI's environment is the user's own and a plugin falls back on it; on the hosted platform it is the worker's, so a plugin reads its settings only from the organization's options and hands a subprocess a base environment plus the credentials it was granted."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from action_platform.core.security.destination import network_policy
from action_platform.plugins.options import FileOptions, Options

BASE_ENV = (
    "PATH",
    "HOME",
    "USER",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TZ",
    "TMPDIR",
    "SYSTEMROOT",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
)


def hosted() -> bool:
    """Whether this process is the hosted platform — the API and its workers, which enforce the network policy."""
    return network_policy().enforce


def machine_env() -> Mapping[str, str]:
    """The process environment a plugin may fall back on: the user's on a machine, nothing on the hosted platform."""
    return {} if hosted() else os.environ


def stored_options(
    slug: str, options: Options | None = None
) -> Options | Mapping[str, Any]:
    """The options a plugin's setting falls back on: the ones handed over, else the plugin's file on a machine and nothing on the hosted platform."""
    if options is not None:
        return options

    return {} if hosted() else FileOptions(slug)


def base_env(granted: Mapping[str, str] | None = None) -> dict[str, str]:
    """The environment of a tool a plugin runs: the process's `BASE_ENV` and `granted` on top, never the rest of the process's variables."""
    found = {k: os.environ[k] for k in BASE_ENV if k in os.environ}

    return {**found, **(granted or {})}


__all__ = ["BASE_ENV", "base_env", "hosted", "machine_env", "stored_options"]

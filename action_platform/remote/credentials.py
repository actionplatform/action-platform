"""Where `action-platform login` keeps the token: the OS keyring (service `action-platform`, one entry per config directory), with the server and scope in ~/.action-platform/credentials.json; without a usable keyring the token stays in that file, mode 600 on POSIX."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import keyring
from keyring.backends import chainer, fail
from rich.console import Console

from action_platform.core.home import home

SERVICE = "action-platform"


def path(profile: str | None = None) -> Path:
    return home(profile) / "credentials.json"


def entry(profile: str | None = None) -> str:
    """The keyring username: the config directory, so every profile has its own entry."""
    return str(home(profile))


@dataclass
class Credentials:
    server: str
    token: str
    scope: str = ""


def usable() -> bool:
    """Whether a real keyring backend is available on this machine."""
    try:
        backend = keyring.get_keyring()

        if isinstance(backend, fail.Keyring) or backend.priority <= 0:
            return False

        if isinstance(backend, chainer.ChainerBackend):
            return bool(backend.backends)

        return True
    except Exception:
        return False


def load(profile: str | None = None) -> Credentials | None:
    """The credentials of `profile`, or of AP_PROFILE when it is None; AP_SERVER and AP_TOKEN win only when no profile is named."""
    env_server, env_token = os.environ.get("AP_SERVER"), os.environ.get("AP_TOKEN")

    if profile is None and env_server and env_token:
        return Credentials(env_server, env_token, os.environ.get("AP_SCOPE", ""))

    file = path(profile)

    if not file.exists():
        return None

    data = json.loads(file.read_text(encoding="utf-8") or "{}")
    server, scope = data.get("server"), data.get("scope", "")

    if not server:
        return None

    token = data.get("token")

    if token:
        _migrate(file, server, token, scope, profile)
        return Credentials(server, token, scope)

    token = _read_keyring(profile)

    return Credentials(server, token, scope) if token else None


def save(creds: Credentials) -> None:
    if _write_keyring(creds.token):
        _write_file(path(), creds.server, creds.scope, None)
        return

    _write_file(path(), creds.server, creds.scope, creds.token)

    if os.name == "nt":
        Console(stderr=True).print(
            "[yellow]warning:[/yellow] no OS keyring available; the token is kept in "
            f"{path()} with the permissions of your user folder"
        )


def clear() -> bool:
    removed = False
    file = path()

    if file.exists():
        file.unlink()
        removed = True

    if usable():
        try:
            keyring.delete_password(SERVICE, entry())
            removed = True
        except Exception:
            pass

    return removed


def _migrate(
    file: Path, server: str, token: str, scope: str, profile: str | None = None
) -> None:
    if _write_keyring(token, profile):
        _write_file(file, server, scope, None)


def _read_keyring(profile: str | None = None) -> str | None:
    if not usable():
        return None

    try:
        return keyring.get_password(SERVICE, entry(profile))
    except Exception:
        return None


def _write_keyring(token: str, profile: str | None = None) -> bool:
    if not usable():
        return False

    try:
        keyring.set_password(SERVICE, entry(profile), token)
        return keyring.get_password(SERVICE, entry(profile)) == token
    except Exception:
        return False


def _write_file(file: Path, server: str, scope: str, token: str | None) -> None:
    """On POSIX, created with mode 600 from the first byte, so no umask window ever exposes the token; on Windows the file inherits the ACL of its folder."""
    data = {"server": server, "scope": scope}

    if token:
        data["token"] = token

    file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)

    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(data, indent=2) + "\n")

    file.chmod(0o600)

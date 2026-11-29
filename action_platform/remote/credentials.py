"""Where `action-platform login` keeps the token: ~/.action-platform/credentials.json, mode 600 on POSIX; on Windows the mode only toggles the read-only flag and the file keeps the ACL of its folder."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from action_platform.core.home import home


def path() -> Path:
    return home() / "credentials.json"


@dataclass
class Credentials:
    server: str
    token: str
    scope: str = ""


def load() -> Credentials | None:
    env_server, env_token = os.environ.get("AP_SERVER"), os.environ.get("AP_TOKEN")

    if env_server and env_token:
        return Credentials(env_server, env_token, os.environ.get("AP_SCOPE", ""))

    file = path()

    if not file.exists():
        return None

    data = json.loads(file.read_text(encoding="utf-8") or "{}")

    if not data.get("server") or not data.get("token"):
        return None

    return Credentials(data["server"], data["token"], data.get("scope", ""))


def save(creds: Credentials) -> None:
    """On POSIX, created with mode 600 from the first byte, so no umask window ever exposes the token; on Windows the file inherits the ACL of its folder."""
    file = path()
    file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)

    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(asdict(creds), indent=2) + "\n")

    file.chmod(0o600)


def clear() -> bool:
    file = path()

    if file.exists():
        file.unlink()
        return True

    return False

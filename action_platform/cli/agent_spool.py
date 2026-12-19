"""Where an agent session goes: the app of the repository under any logged-in profile, else the organization of the default profile, else a spool on disk that later hook runs replay with the session's real times."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from action_platform.core.config import Config
from action_platform.core.files import CONFIG_FILE
from action_platform.core.home import PROFILE_NAME, RESERVED, home
from action_platform.remote import credentials
from action_platform.remote.client import Remote

ROOT = Path.home() / ".cache" / "action-platform" / "agent-sessions"
SPOOL = ROOT / "spool"
FRESH_SECONDS = 15


@dataclass
class Place:
    """Where a session was opened: the profile whose token opened it, and the app or, without one, the organization."""

    session: str
    profile: str | None
    organization: str | None = None
    project: str | None = None
    app: str | None = None


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def profiles() -> list[str | None]:
    """Every profile with credentials: the current one first, then the default, then the rest by name."""
    found: list[str | None] = [None, ""]
    root = home("")

    if root.is_dir():
        found += sorted(
            p.name
            for p in root.iterdir()
            if p.is_dir()
            and PROFILE_NAME.match(p.name)
            and p.name not in RESERVED
            and (p / "credentials.json").exists()
        )

    return found


def remotes() -> list[tuple[str | None, Remote]]:
    """A client per distinct login, in the order of `profiles`."""
    seen: set[tuple[str, str]] = set()
    found: list[tuple[str | None, Remote]] = []

    for name in profiles():
        try:
            creds = credentials.load(name)
        except Exception:
            continue

        if creds is None or (creds.server, creds.token) in seen:
            continue

        seen.add((creds.server, creds.token))
        found.append((name, Remote(creds.server, creds.token)))

    return found


def remote_of(profile: str | None) -> Remote | None:
    creds = credentials.load(profile)

    return Remote(creds.server, creds.token) if creds else None


def app_name(cwd: Path) -> str | None:
    """The platform app the directory's repository declares in its platform.toml, looked up from `cwd` to the root."""
    if not cwd.is_dir():
        return None

    for folder in (cwd, *cwd.parents):
        file = folder / CONFIG_FILE

        if file.exists():
            try:
                return Config.from_toml(file).project_name or None
            except Exception:
                return None

    return None


def body_of(record: dict[str, Any]) -> dict[str, Any]:
    keys = ("provider", "title", "model", "issue", "branch", "repository", "started_at")

    return {k: record[k] for k in keys if isinstance(record.get(k), str) and record[k]}


def open_session(record: dict[str, Any]) -> Place:
    """Open the record's session on its app under the first profile that has it, else on the default profile's organization; raises when no login reaches the platform."""
    logins = remotes()

    if not logins:
        raise RuntimeError("not logged in")

    wanted = record.get("app") or app_name(Path(str(record.get("cwd") or "")))
    body = body_of(record)

    if wanted:
        for profile, remote in logins:
            try:
                projects = remote.projects()
            except Exception:
                continue

            for project in projects:
                for row in project.apps:
                    if wanted in (row.registry_id, row.id, row.name):
                        org = project.organization.id if project.organization else None
                        made = remote.create_agent_session(
                            project.id, row.id, body, org
                        )

                        return Place(made.id, profile, org, project.id, row.id)

    profile, remote = logins[0]
    made = remote.create_organization_agent_session(body)

    return Place(made.id, profile)


def close_session(place: dict[str, Any], status: str, closed_at: str | None) -> None:
    remote = remote_of(place.get("profile"))

    if remote is None:
        raise RuntimeError("not logged in")

    body = {"status": status, **({"closed_at": closed_at} if closed_at else {})}

    if place.get("app") and place.get("project"):
        remote.close_agent_session(
            place["project"],
            place["app"],
            place["session"],
            body,
            place.get("organization"),
        )

        return

    remote.close_organization_agent_session(
        place["session"], body, place.get("organization")
    )


def spool_file(key: str) -> Path:
    return SPOOL / f"{key}.json"


def read(file: Path) -> dict[str, Any]:
    try:
        found = json.loads(file.read_text(encoding="utf-8") or "{}")
    except (OSError, ValueError):
        return {}

    return found if isinstance(found, dict) else {}


def write(file: Path, record: dict[str, Any]) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".tmp")
    temporary.write_text(json.dumps(record), encoding="utf-8")
    os.replace(temporary, file)


def replay(file: Path, state: Path) -> None:
    """Send one spooled record where it belongs, then forget it: close an opened session, or open it with its real start, and close it too when it already ended."""
    record = read(file)

    if not record:
        file.unlink(missing_ok=True)

        return

    if record.get("place"):
        close_session(
            record["place"], record.get("status") or "done", record.get("closed_at")
        )
        file.unlink(missing_ok=True)
        state.unlink(missing_ok=True)

        return

    place = asdict(open_session(record))

    if record.get("closed_at"):
        write(file, {**record, "place": place})
        close_session(place, record.get("status") or "done", record["closed_at"])
        file.unlink(missing_ok=True)
        state.unlink(missing_ok=True)

        return

    write(state, place)
    file.unlink(missing_ok=True)


def flush(states: Path, deadline: float, skip: str | None = None) -> int:
    """Replay every spooled record older than a few seconds until `deadline`; the ones that still fail stay for the next run."""
    if not SPOOL.is_dir():
        return 0

    sent = 0

    for file in sorted(SPOOL.glob("*.json")):
        if time.monotonic() >= deadline:
            break

        if file.stem == skip:
            continue

        try:
            if time.time() - file.stat().st_mtime < FRESH_SECONDS and skip is not None:
                continue

            replay(file, states / file.stem)
            sent += 1
        except Exception:
            continue

    return sent

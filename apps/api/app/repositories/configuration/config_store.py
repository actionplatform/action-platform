"""The app's configuration — the tables of platform.toml — as the platform keeps it: the database is the source of truth between syncs; a platform.toml that changed in the repository since it was last imported or exported wins on the next sync."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import tomllib

from action_platform.core.config import Config
from action_platform.core.files import CONFIG_FILE
from action_platform.core.manifest.manifest import dump_toml
from app.core.db.models import AppConfig

Frozen = Callable[[str, dict, dict], list[str]]
FREEZES: list[Frozen] = []
UNCHANGED: Any = object()

TABLES = (
    "project",
    "source_host",
    "release",
    "deploy",
    "services",
    "components",
    "gitflow",
    "links",
)


class ConfigStore:
    def __init__(self, database: Any) -> None:
        self.database = database

    def get(self, registry_id: str) -> dict | None:
        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            return json.loads(row.data) if row else None

    def set(self, registry_id: str, data: dict, file_hash: str | None = None) -> dict:
        return self._write(registry_id, data, file_hash)

    def _write(
        self,
        registry_id: str,
        data: dict,
        file_hash: str | None,
        held: dict | None = UNCHANGED,
    ) -> dict:
        clean = {k: v for k, v in data.items() if k in TABLES}

        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            if row is None:
                row = AppConfig(registry_id=registry_id)
                s.add(row)

            row.data = json.dumps(clean)

            if file_hash is not None:
                row.file_hash = file_hash

            if held is not UNCHANGED:
                row.held = json.dumps(held) if held else None

            s.commit()

        return clean

    def merge(self, registry_id: str, root: Path, **tables: dict) -> dict:
        """An overlay or a service wrote tables into the clone's platform.toml: the record takes them, and the file as it is now counts as seen."""
        data = {**self.resolve(registry_id, root), **tables}
        file = root / CONFIG_FILE
        digest = _digest(file.read_text(encoding="utf-8")) if file.exists() else None

        return self.set(registry_id, data, digest)

    def adopt(self, registry_id: str, root: Path, keep: bool = False) -> bool:
        """On sync: when the clone's platform.toml differs from the one last imported or exported, it replaces what the platform keeps; with `keep` (a work branch or a pending edit), the stored deploy targets and branch protection stay. Targets or protection that would reach a frozen scope (`use_freezes`) stay too and wait in `held` until the freeze lifts. Returns whether it adopted anything."""
        file = root / CONFIG_FILE

        return self.adopt_text(
            registry_id,
            file.read_text(encoding="utf-8") if file.exists() else None,
            keep,
        )

    def adopt_text(
        self, registry_id: str, text: str | None, keep: bool = False
    ) -> bool:
        """`adopt` for a platform.toml read from the host instead of a clone."""
        if text is None:
            return False

        digest = _digest(text)

        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)
            seen = row.file_hash if row else None
            stored = json.loads(row.data) if row else None
            waiting = json.loads(row.held) if row and row.held else None

        if seen == digest and waiting is None:
            return False

        data = tomllib.loads(text)
        held: dict | None = UNCHANGED if keep else None

        if keep and stored is not None:
            data = _keeping(data, stored)
        elif FREEZES and stored is not None:
            if waiting is not None and waiting.get("digest") == digest:
                data = _keeping(stored, data)

            scopes = FREEZES[0](registry_id, stored, data)

            if scopes:
                held = {
                    "scopes": scopes,
                    "deploy": data.get("deploy"),
                    "protection": _protection(data),
                    "digest": digest,
                }
                data = _keeping(data, stored)

        mark = seen if keep or (held and held is not UNCHANGED) else digest
        adopted = stored is None or _tables(data) != _tables(stored)
        self._write(registry_id, data if adopted else stored or {}, mark, held)

        return adopted

    def forget_file(self, registry_id: str) -> None:
        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            if row is not None:
                row.file_hash = None
                s.commit()

    def held(self, registry_id: str) -> dict | None:
        """The deploy targets and branch protection a sync kept back while a freeze holds the scopes it names; None when nothing waits."""
        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            return json.loads(row.held) if row and row.held else None

    def delete(self, registry_id: str) -> None:
        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            if row is not None:
                s.delete(row)
                s.commit()

    def resolve(self, registry_id: str, root: Path) -> dict:
        """The stored configuration; on first sight, what the clone's platform.toml says, remembered from then on."""
        file = root / CONFIG_FILE

        return self.resolve_text(
            registry_id, file.read_text(encoding="utf-8") if file.exists() else None
        )

    def resolve_text(self, registry_id: str, text: str | None) -> dict:
        """`resolve` for a platform.toml read from the host instead of a clone."""
        stored = self.get(registry_id)

        if stored is not None:
            return stored

        if text is None:
            return {}

        return self.set(registry_id, tomllib.loads(text), _digest(text))

    def config(self, registry_id: str, root: Path) -> Config:
        return Config.from_dict(self.resolve(registry_id, root))

    def config_text(self, registry_id: str, text: str | None) -> Config:
        """`config` for a platform.toml read from the host instead of a clone."""
        return Config.from_dict(self.resolve_text(registry_id, text))

    def config_of(self, registry_id: str) -> Config:
        """The stored configuration without a clone — empty when the app was never opened."""
        return Config.from_dict(self.get(registry_id) or {})

    def render(self, registry_id: str, root: Path) -> str:
        return dump_toml(self.resolve(registry_id, root))

    def export(self, registry_id: str, root: Path) -> Path:
        """Write the mirror: platform.toml in the clone from what the platform keeps, with the file's own tables the platform does not keep, such as [[scopes]]; the file written is the one the next sync compares against."""
        file = root / CONFIG_FILE
        current = file.read_text(encoding="utf-8") if file.exists() else None
        text = dump_toml(_with_own(self.resolve(registry_id, root), current))
        file.write_text(text, encoding="utf-8")

        with self.database.session() as s:
            row = s.get(AppConfig, registry_id)

            if row is not None:
                row.file_hash = _digest(text)
                s.commit()

        return file


def use_freezes(check: Frozen | None) -> None:
    """The check naming the frozen scopes a new platform.toml would reach."""
    FREEZES.clear()

    if check is not None:
        FREEZES.append(check)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _with_own(data: dict, file: str | None) -> dict:
    """`data` with the top-level tables of `file` outside TABLES, in the file's order."""
    if file is None:
        return data

    try:
        current = tomllib.loads(file)
    except tomllib.TOMLDecodeError:
        return data

    own = {k: v for k, v in current.items() if k not in TABLES}

    return {**data, **own}


def _keeping(data: dict, stored: dict) -> dict:
    """`data` with the deploy targets and branch protection of `stored`."""
    kept = {k: v for k, v in data.items() if k != "deploy"}

    if "deploy" in stored:
        kept["deploy"] = stored["deploy"]

    gitflow = {
        k: v for k, v in (data.get("gitflow") or {}).items() if k != "protection"
    }
    protection = (stored.get("gitflow") or {}).get("protection")

    if protection is not None:
        gitflow["protection"] = protection

    if gitflow:
        kept["gitflow"] = gitflow
    else:
        kept.pop("gitflow", None)

    return kept


def _protection(data: dict) -> Any:
    return (data.get("gitflow") or {}).get("protection")


def _tables(data: dict) -> dict:
    return {k: v for k, v in data.items() if k in TABLES}

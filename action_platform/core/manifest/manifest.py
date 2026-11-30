"""platform.toml: the file that declares a project. Read and edit its tables without touching the rest."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import tomllib

from action_platform.core.exception import TemplateError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.target_edit import entry_of, put_target
from action_platform.core.targets import parse_targets

_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}

OWNER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
TABLE_HEADER = re.compile(r"^\s*\[")
DEPLOY_HEADER = re.compile(r"^\s*\[\[?\s*deploy\s*[\].]")
REPO_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"
)


def toml_str(value: str) -> str:
    """`value` as a TOML basic string, quotes included: anything the user typed stays inside the quotes."""
    out = []

    for ch in value:
        if ch in _ESCAPES:
            out.append(_ESCAPES[ch])
        elif ord(ch) < 0x20 or ch == "\x7f":
            out.append(f"\\u{ord(ch):04X}")
        else:
            out.append(ch)

    return '"' + "".join(out) + '"'


def toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, int | float):
        return str(value)

    if isinstance(value, list):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"

    return toml_str(str(value))


def dump_toml(data: dict, prefix: str = "") -> str:
    """The tables of platform.toml as text: scalars of a table first, then its sub-tables as `[a.b]` and its arrays of tables as `[[a.b]]` — enough for what the platform writes, no inline tables."""
    lines: list[str] = []
    arrays = {k: v for k, v in data.items() if _is_array_of_tables(v)}
    scalars = {
        k: v for k, v in data.items() if not isinstance(v, dict) and k not in arrays
    }
    tables = {k: v for k, v in data.items() if isinstance(v, dict)}

    if prefix and (scalars or not tables):
        lines.append(f"[{prefix}]")

    for key, value in scalars.items():
        lines.append(f"{key} = {toml_value(value)}")

    if prefix and (scalars or not tables):
        lines.append("")

    for key, value in tables.items():
        lines.append(dump_toml(value, f"{prefix}.{key}" if prefix else key))

    for key, items in arrays.items():
        path = f"{prefix}.{key}" if prefix else key

        for item in items:
            lines.append(f"[[{path}]]")
            lines.extend(f"{k} = {toml_value(v)}" for k, v in item.items())
            lines.append("")

    return "\n".join(line for line in lines if line is not None).rstrip("\n") + "\n"


def _is_array_of_tables(value: object) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, dict) for item in value)
    )


def check_owner(owner: str) -> str:
    if not OWNER_RE.match(owner):
        raise TemplateError(f"invalid repository owner: {owner!r}")

    return owner


def check_repo(repo: str) -> str:
    if not REPO_RE.match(repo):
        raise TemplateError(f"invalid repository name: {repo!r} (expected owner/name)")

    return repo


class Manifest:
    """platform.toml as an object: parsed once, edited table by table, the rest of the file left as written."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    @classmethod
    def of(cls, project: Path) -> Manifest:
        return cls(Path(project) / CONFIG_FILE)

    @property
    def exists(self) -> bool:
        return self.path.exists()

    def text(self) -> str:
        return self.path.read_text(encoding="utf-8")

    def data(self) -> dict:
        if not self.path.exists():
            raise TemplateError(f"{CONFIG_FILE} not found in {self.path.parent}")

        return tomllib.loads(self.path.read_text(encoding="utf-8"))

    @property
    def project(self) -> dict:
        data = self.data()
        meta = dict(data.get("project", {}))
        repo = data.get("source_host", {}).get("repo", "")

        if "/" in repo:
            meta["github_owner"] = repo.split("/", 1)[0]

        return meta

    @property
    def source_host(self) -> dict:
        return dict(self.data().get("source_host", {}))

    @property
    def services(self) -> dict:
        return dict(self.data().get("services", {}))

    def rename(self, name: str) -> None:
        """Replace the first `name = "…"` line — the [project] name a template ships with."""
        self.path.write_text(
            re.sub(
                r'(?m)^name\s*=\s*".*"$',
                lambda _: f"name = {toml_str(name)}",
                self.text(),
                count=1,
            ),
            encoding="utf-8",
        )

    def set_owner(self, owner: str) -> None:
        """Point [source_host] repo at `owner`, keeping the repository name; nothing when there is no [source_host]."""
        check_owner(owner)
        text = self.text()

        if "[source_host]" not in text:
            return

        self.path.write_text(
            re.sub(
                r'(?m)^repo\s*=\s*"[^/"]+/',
                lambda _: f'repo = "{owner}/',
                text,
                count=1,
            ),
            encoding="utf-8",
        )

    def set_description(self, description: str) -> None:
        """Put `description` first in [project]."""
        self.path.write_text(
            self.text().replace(
                "[project]\n",
                f"[project]\ndescription = {toml_str(description)}\n",
                1,
            ),
            encoding="utf-8",
        )

    def set_source_host(
        self, kind: str, repo: str, base_url: str | None = None
    ) -> None:
        """Replace (or add) the [source_host] table."""
        text = self.text()
        block = f"[source_host]\nkind = {toml_str(kind)}\nrepo = {toml_str(check_repo(repo))}\n"

        if base_url:
            block += f"base_url = {toml_str(base_url)}\n"

        if "[source_host]" in text:
            text = re.sub(r"\[source_host\]\n(?:[^\[\n][^\n]*\n?)*", block, text)
        else:
            text = text.rstrip("\n") + "\n\n" + block

        self.path.write_text(text, encoding="utf-8")

    def set_deploy_target(
        self, target: str, fields: dict[str, Any] | None = None
    ) -> None:
        """`target` as the platform's deploy target. With `fields`, what its overlay sets (provider options, `run_by`, `workflow`), the whole entry replaces the target of that name, else the short-form one, and the other targets stay."""
        if fields:
            self.set_deploy(self._with_target(target, fields))
            return

        text = self.text()
        line = f"target = {toml_str(target)}"

        if "[deploy]" not in text:
            self.path.write_text(
                text.rstrip("\n") + f"\n\n[deploy]\n{line}\n", encoding="utf-8"
            )
            return

        lines = text.splitlines()

        for i, current in enumerate(lines):
            if current.strip().startswith("target ="):
                lines[i] = line
                break
        else:
            lines.insert(lines.index("[deploy]") + 1, line)

        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _with_target(self, target: str, fields: dict[str, Any]) -> dict:
        current = dict(self.data().get("deploy") or {})
        options = {k: v for k, v in fields.items() if k != "run_by"}
        entry = {
            **entry_of(
                target, target, str(fields.get("run_by") or "platform"), options=options
            ),
            "overlay": True,
        }
        names = {spec.name for spec in parse_targets(current)}
        short = str(current.get("target") or "") or None

        return put_target(current, entry, target if target in names else short)

    def set_deploy(self, deploy: dict) -> None:
        """Replace `[deploy]` and its sub-tables with `deploy`, where the first of them stood; the rest of the file stays as written."""
        kept: list[str] = []
        at: int | None = None
        skipping = False

        for line in self.text().splitlines():
            if TABLE_HEADER.match(line):
                skipping = bool(DEPLOY_HEADER.match(line))

                if skipping and at is None:
                    at = len(kept)

            if not skipping:
                kept.append(line)

        block = dump_toml({"deploy": deploy}).splitlines() if deploy else []

        if at is None:
            while kept and not kept[-1].strip():
                kept.pop()

            at = len(kept)
            block = ["", *block] if kept and block else block
        elif at < len(kept) and kept[at].strip() and block:
            block = [*block, ""]

        kept[at:at] = block
        self.path.write_text("\n".join(kept) + "\n", encoding="utf-8")

    def set_project(self, fields: dict[str, str]) -> None:
        """Replace (or add) these string keys of [project], leaving its other keys, comments and the other tables as written."""
        lines = self.text().splitlines()
        start = next(
            (i for i, line in enumerate(lines) if line.strip() == "[project]"), None
        )

        if start is None:
            lines[:0] = ["[project]", ""]
            start = 0

        end = next(
            (
                i
                for i in range(start + 1, len(lines))
                if lines[i].lstrip().startswith("[")
            ),
            len(lines),
        )
        last = start

        for i in range(start + 1, end):
            if lines[i].strip() and not lines[i].lstrip().startswith("#"):
                last = i

        missing = []

        for key, value in fields.items():
            line = f"{key} = {toml_str(value)}"

            for i in range(start + 1, end):
                if re.match(rf"\s*{re.escape(key)}\s*=", lines[i]):
                    lines[i] = line
                    break
            else:
                missing.append(line)

        lines[last + 1 : last + 1] = missing
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def set_service(self, name: str, provider: str) -> None:
        text = self.text()
        line = f"{name} = {toml_str(provider)}"

        if "[services]" not in text:
            self.path.write_text(
                text.rstrip("\n") + f"\n\n[services]\n{line}\n", encoding="utf-8"
            )
            return

        lines = text.splitlines()
        start = lines.index("[services]")
        end = next(
            (i for i in range(start + 1, len(lines)) if lines[i].startswith("[")),
            len(lines),
        )

        for i in range(start + 1, end):
            if lines[i].split("=")[0].strip() == name:
                lines[i] = line
                break
        else:
            lines.insert(end, line)

        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_source_host(
    path: Path, kind: str, repo: str, base_url: str | None = None
) -> None:
    Manifest(path).set_source_host(kind, repo, base_url)


def read_platform(project: Path) -> dict:
    return Manifest.of(project).project


def write_deploy_target(path: Path, target: str) -> None:
    Manifest(path).set_deploy_target(target)


def write_service(path: Path, name: str, provider: str) -> None:
    Manifest(path).set_service(name, provider)

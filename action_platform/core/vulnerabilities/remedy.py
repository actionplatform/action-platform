"""What moves each vulnerable package to its fixed version: the bump per lockfile, the manifest edits, the package manager command that relocks, and what is still vulnerable afterwards."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import cmp_to_key
from pathlib import Path
from typing import Any, Protocol

import tomllib

from action_platform.core.process import resolve
from action_platform.core.vulnerabilities.engines import admits, version as semver
from action_platform.core.vulnerabilities.lockfiles import lockfile_of, parse
from action_platform.core.vulnerabilities.packages import (
    PYPI,
    compare,
    major_line,
    osv_name,
)
from action_platform.core.vulnerabilities.toolchain import WORKFLOWS, detect
from action_platform.runtime.logging import emit

NPM = "npm"
PNPM = "pnpm"
YARN = "yarn"
POETRY = "poetry"
UV = "uv"
REQUIREMENTS = "requirements"
MANAGERS = {
    "package-lock.json": NPM,
    "pnpm-lock.yaml": PNPM,
    "yarn.lock": YARN,
    "poetry.lock": POETRY,
    "uv.lock": UV,
}
UNSUPPORTED = {
    "go.mod": "go",
    "go.sum": "go",
    "Cargo.lock": "cargo",
    "composer.lock": "composer",
    "Gemfile.lock": "bundler",
    "pom.xml": "maven",
    "packages.lock.json": "nuget",
    "mix.lock": "mix",
    "Package.resolved": "swiftpm",
}
NODE = (NPM, PNPM, YARN)
PYTHON = (POETRY, UV)
COMPANIONS = {NPM: "package.json", PNPM: "package.json", YARN: "package.json"}
COMPANIONS |= {POETRY: "pyproject.toml", UV: "pyproject.toml"}
NODE_TABLES = ("dependencies", "devDependencies", "optionalDependencies")
PNPM_WORKSPACE = "pnpm-workspace.yaml"
TIMEOUT = 900
SAFE_ENV = (
    "PATH",
    "HOME",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "XDG_CACHE_HOME",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "NODE_EXTRA_CA_CERTS",
    "COREPACK_HOME",
    "UV_CACHE_DIR",
    "POETRY_CACHE_DIR",
    "npm_config_cache",
)
TOOL_ENV = {
    "CI": "1",
    "COREPACK_ENABLE_DOWNLOAD_PROMPT": "0",
    "POETRY_NO_INTERACTION": "1",
    "POETRY_VIRTUALENVS_CREATE": "false",
    "YARN_ENABLE_IMMUTABLE_INSTALLS": "false",
    "npm_config_audit": "false",
    "npm_config_fund": "false",
    "npm_config_update_notifier": "false",
}

_SIMPLE_NODE = re.compile(r"^(\^|~|>=|=)?\s*v?(\d+(?:\.\d+){0,2}(?:[-+][\w.+-]*)?)$")
_PROTOCOL = re.compile(r"[:/]")
_PEP508 = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*\(?([^;()]*)\)?\s*(;.*)?$"
)
_CLAUSE = re.compile(r"^(===|==|~=|!=|<=|>=|<|>|\^|~)?\s*(.+)$")
_SECTION = re.compile(r"^\s*\[([^\[\]]+)\]\s*(#.*)?$")
_POETRY_LINE = re.compile(r"^(\s*)([\"']?)([A-Za-z0-9][A-Za-z0-9._-]*)\2(\s*=\s*)(.*)$")
_TOML_STRING = re.compile(r"^([\"'])([^\"']*)\1(.*)$")
_TOML_VERSION = re.compile(r"(\bversion\s*=\s*)([\"'])([^\"']*)\2")
_YAML_OVERRIDES = re.compile(r"^overrides:\s*(#.*)?$")
_YAML_KEY = re.compile(r"^\s*([\"']?)([^\"':]+)\1\s*:")
_PIN = re.compile(
    r"^(\s*)([A-Za-z0-9][A-Za-z0-9._-]*)(\s*\[[^\]]*\])?(\s*===?\s*)([^\s;\\#,]+)"
)

_LOG_POINTER = re.compile(
    r"complete log of this run|verbose log|log files were not written|/_logs/",
    re.IGNORECASE,
)
_ERROR_LINE = re.compile(r"npm (error|ERR!)|ERR_PNPM_\w+|\berror\b", re.IGNORECASE)
_WORKER_PATH = re.compile(
    r"(?<![\w/:.@-])(?:~/|/(?:home|root|tmp|var|private|Users|opt|app|srv|workspace)\b)[^\s'\"`:,;()]*"
)
REASON_LINES = 12
REASON_CHARS = 1500

Runner = Callable[[list[str], Path], "subprocess.CompletedProcess[str]"]
log = logging.getLogger(__name__)


class Releases(Protocol):
    def dependencies(self, name: str) -> dict[str, dict[str, str]] | None: ...


@dataclass(frozen=True)
class Vulnerable:
    """One open finding: a package at a version in a lockfile, and the version that fixes it."""

    lockfile: str
    ecosystem: str
    package: str
    version: str
    fix: str | None
    direct: bool | None = None
    vuln_id: str = ""


@dataclass(frozen=True)
class Bump:
    lockfile: str
    ecosystem: str
    package: str
    versions: tuple[str, ...]
    target: str
    direct: bool
    vulns: tuple[str, ...]
    parents: tuple[tuple[tuple[str, str], ...], ...] = ()

    @property
    def line(self) -> tuple[int, ...]:
        return major_line(self.versions[0])

    @property
    def directory(self) -> str:
        return self.lockfile.rsplit("/", 1)[0] if "/" in self.lockfile else ""

    @property
    def label(self) -> str:
        return f"{self.package} {', '.join(self.versions)} → {self.target}"


@dataclass(frozen=True)
class Covered:
    """A transitive finding the bump of its parent fixes: the child is not bumped on its own."""

    bump: Bump
    parent: str


@dataclass(frozen=True)
class Left:
    bump: Bump
    reason: str


@dataclass
class Result:
    fixed: list[Bump] = field(default_factory=list)
    left: list[Left] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)


def _by_version(values: Iterable[str]) -> list[str]:
    return sorted(set(values), key=cmp_to_key(compare))


def _python_name(name: str) -> str:
    return osv_name(PYPI, name)


def manager_of(lockfile: str) -> str | None:
    """The tool that owns `lockfile`: npm, pnpm, yarn, poetry, uv, requirements, or one of UNSUPPORTED that no remedy rewrites yet; None for a file no bump can rewrite."""
    name = lockfile.rsplit("/", 1)[-1]

    if name in MANAGERS:
        return MANAGERS[name]

    if name in UNSUPPORTED:
        return UNSUPPORTED[name]

    return REQUIREMENTS if lockfile_of(name) is not None else None


def bumps(rows: Iterable[Vulnerable]) -> list[Bump]:
    """One bump per lockfile, package and installed major line: the highest version inside that line's fixes that fixes every open vulnerability of it; a finding with no fix moves nothing."""
    groups: dict[tuple[str, str, tuple[int, ...]], list[Vulnerable]] = {}

    for row in rows:
        if not row.fix or compare(row.version, row.fix) >= 0:
            continue

        if manager_of(row.lockfile) is None:
            continue

        groups.setdefault(
            (row.lockfile, row.package, major_line(row.version)), []
        ).append(row)

    out = []

    for (lockfile, package, _), found in sorted(groups.items()):
        out.append(
            Bump(
                lockfile=lockfile,
                ecosystem=found[0].ecosystem,
                package=package,
                versions=tuple(_by_version(r.version for r in found)),
                target=_by_version(r.fix for r in found if r.fix)[-1],
                direct=any(r.direct for r in found),
                vulns=tuple(sorted({r.vuln_id for r in found if r.vuln_id})),
            )
        )

    return out


def is_berry(yarn_lock: str) -> bool:
    return "__metadata:" in yarn_lock


def _tool(manager: str, version: str | None) -> list[str]:
    return ["npx", "--yes", f"{manager}@{version}"] if version else [manager]


def lock_command(
    manager: str, bumps: Sequence[Bump], lock_text: str = "", version: str | None = None
) -> list[str] | None:
    """The command that rewrites the lockfile of `manager` without installing the project or running its scripts, with npm or pnpm at `version` when CI pins one; None for a requirements file, which is edited in place."""
    if manager == NPM:
        return [
            *_tool(NPM, version),
            "install",
            "--package-lock-only",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
        ]

    if manager == PNPM:
        return [*_tool(PNPM, version), "install", "--lockfile-only", "--ignore-scripts"]

    if manager == YARN:
        if is_berry(lock_text):
            return ["yarn", "install", "--mode=update-lockfile"]

        return [
            "yarn",
            "install",
            "--ignore-scripts",
            "--non-interactive",
            "--ignore-engines",
        ]

    names = list(dict.fromkeys(b.package for b in bumps))

    if manager == POETRY:
        return ["poetry", "update", "--lock", "--no-interaction", *names]

    if manager == UV:
        return ["uv", "lock", *[a for n in names for a in ("--upgrade-package", n)]]

    return None


def _indent(text: str) -> str | int:
    match = re.search(r"^\{\s*\n([ \t]+)\S", text)

    return match.group(1) if match else 2


def _dump_json(data: dict[str, Any], like: str) -> str:
    out = json.dumps(data, indent=_indent(like), ensure_ascii=False)

    return out + "\n" if like.endswith("\n") else out


def _node_spec(spec: str, target: str) -> str | None:
    value = spec.strip()

    if _PROTOCOL.search(value):
        return None

    match = _SIMPLE_NODE.match(value)

    if match is None:
        return f"^{target}"

    prefix = match.group(1) or ""

    return f"{'' if prefix == '=' else prefix}{target}"


def _override_table(data: dict[str, Any], manager: str) -> dict[str, Any]:
    if manager == PNPM:
        pnpm = data.setdefault("pnpm", {})

        return pnpm.setdefault("overrides", {})

    return data.setdefault("resolutions" if manager == YARN else "overrides", {})


def _scoped_key(manager: str, chain: tuple[tuple[str, str], ...], package: str) -> str:
    parent, version = chain[-1]

    if manager == PNPM:
        return f"{parent}@{version}>{package}"

    return "/".join([*(name for name, _ in chain), package])


def _set_scoped(data: dict[str, Any], manager: str, bump: Bump) -> None:
    table = _override_table(data, manager)
    value = f"^{bump.target}"

    for chain in bump.parents:
        if manager != NPM:
            table[_scoped_key(manager, chain, bump.package)] = value
            continue

        node = table

        for name, _ in chain:
            current = node.get(name)

            if not isinstance(current, dict):
                current = {".": current} if isinstance(current, str) else {}
                node[name] = current

            node = current

        node[bump.package] = value


def _set_override(data: dict[str, Any], manager: str, bump: Bump, listed: bool) -> None:
    if bump.parents:
        _set_scoped(data, manager, bump)
        return

    table = _override_table(data, manager)
    value = f"${bump.package}" if manager == NPM and listed else f"^{bump.target}"
    current = table.get(bump.package)

    if isinstance(current, dict):
        current["."] = value
    else:
        table[bump.package] = value


def raise_node(
    package_json: str, manager: str, bumps: Sequence[Bump], force: bool = False
) -> tuple[str, list[Left]]:
    """package.json with every direct dependency raised to its target and every other one overridden (`overrides`, `pnpm.overrides`, `resolutions`), under the parents that pull it in when `parents` scopes it; with `force`, every bump is overridden. Answers the new text and the bumps it could not place."""
    data = json.loads(package_json)
    left: list[Left] = []

    for bump in bumps:
        listed = [
            t
            for t in NODE_TABLES
            if bump.package in (data.get(t) or {}) and not force and not bump.parents
        ]

        if not listed:
            in_tables = any(bump.package in (data.get(t) or {}) for t in NODE_TABLES)
            _set_override(data, manager, bump, in_tables)
            continue

        for table in listed:
            spec = _node_spec(str(data[table][bump.package]), bump.target)

            if spec is None:
                left.append(
                    Left(bump, "its version comes from a git, file or alias spec")
                )
                break

            data[table][bump.package] = spec

    return _dump_json(data, package_json), left


def pnpm_workspace(text: str | None, bumps: Sequence[Bump]) -> str:
    """pnpm-workspace.yaml with an `overrides` entry per bump, where pnpm 10 and later read them; other keys and entries are kept."""
    lines = (text or "").splitlines()
    entries = {
        key: f"^{b.target}"
        for b in bumps
        for key in (
            [_scoped_key(PNPM, c, b.package) for c in b.parents]
            if b.parents
            else [b.package]
        )
    }
    start = next(
        (i for i, line in enumerate(lines) if _YAML_OVERRIDES.match(line)), None
    )

    if start is None:
        lines.append("overrides:")
        start = len(lines) - 1

    end = start + 1

    while end < len(lines) and (
        lines[end].startswith((" ", "\t")) or not lines[end].strip()
    ):
        end += 1

    kept = [
        line
        for line in lines[start + 1 : end]
        if line.strip()
        and ((key := _YAML_KEY.match(line)) is None or key.group(2) not in entries)
    ]
    lines[start + 1 : end] = kept + [f"  '{n}': '{v}'" for n, v in entries.items()]

    return "\n".join(lines) + "\n"


def _satisfies(version: str, op: str, bound: str) -> bool:
    if bound.endswith(".*"):
        return True

    order = compare(version, bound)

    return {
        "<": order < 0,
        "<=": order <= 0,
        "!=": order != 0,
    }.get(op, True)


def _raised_pep440(spec: str, target: str) -> str:
    kept = []

    for clause in (c.strip() for c in spec.split(",")):
        match = _CLAUSE.match(clause) if clause else None

        if match is None:
            continue

        op, bound = match.group(1) or "", match.group(2).strip()

        if op in ("<", "<=", "!=") and _satisfies(target, op, bound):
            kept.append(f"{op}{bound}")

    return ",".join([f">={target}", *kept])


def _raised_poetry(spec: str, target: str) -> str:
    value = spec.strip()

    if value.startswith("^"):
        return f"^{target}"

    if value.startswith("~") and not value.startswith("~="):
        return f"~{target}"

    if re.fullmatch(r"==?\s*v?\d[\w.+-]*|v?\d[\w.+-]*", value):
        return target

    return _raised_pep440(value, target)


def _requirement(text: str, target: str) -> str | None:
    match = _PEP508.match(text)

    if match is None or "@" in text.split(";", 1)[0]:
        return None

    name, extras, _, marker = match.groups()
    out = f"{name}{extras or ''}{_raised_pep440(match.group(3) or '', target)}"

    return f"{out}; {marker.lstrip(';').strip()}" if marker else out


def _escaped(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _pep508_strings(data: dict[str, Any]) -> list[str]:
    project = data.get("project") or {}
    found: list[str] = list(project.get("dependencies") or [])

    for extra in (project.get("optional-dependencies") or {}).values():
        found += list(extra or [])

    for group in (data.get("dependency-groups") or {}).values():
        found += [s for s in group or [] if isinstance(s, str)]

    return [s for s in found if isinstance(s, str)]


def _poetry_section(name: str) -> bool:
    parts = [p.strip().strip("\"'") for p in name.split(".")]

    if parts[:2] != ["tool", "poetry"]:
        return False

    rest = parts[2:]

    return rest in (["dependencies"], ["dev-dependencies"]) or (
        len(rest) == 3 and rest[0] == "group" and rest[2] == "dependencies"
    )


def _raised_poetry_value(value: str, target: str) -> str | None:
    string = _TOML_STRING.match(value)

    if string:
        quote, spec, tail = string.groups()

        return f"{quote}{_raised_poetry(spec, target)}{quote}{tail}"

    if value.lstrip().startswith("{"):
        inline = _TOML_VERSION.search(value)

        if inline is None:
            return None

        head, quote, spec = inline.groups()
        raised = f"{head}{quote}{_raised_poetry(spec, target)}{quote}"

        return value[: inline.start()] + raised + value[inline.end() :]

    return None


def raise_pyproject(pyproject: str, bumps: Sequence[Bump]) -> tuple[str, list[Bump]]:
    """pyproject.toml with the constraint of each direct dependency in `bumps` raised to its target, in PEP 621 lists, dependency groups and Poetry tables; answers the new text and the bumps it raised."""
    try:
        data = tomllib.loads(pyproject)
    except tomllib.TOMLDecodeError:
        return pyproject, []

    wanted = {_python_name(b.package): b for b in bumps}
    raised: dict[str, Bump] = {}
    text = pyproject

    for requirement in dict.fromkeys(_pep508_strings(data)):
        match = _PEP508.match(requirement)

        if match is None:
            continue

        bump = wanted.get(_python_name(match.group(1)))
        new = _requirement(requirement, bump.target) if bump else None

        if bump is None or new is None or new == requirement:
            continue

        forms = [
            (f'"{_escaped(requirement)}"', f'"{_escaped(new)}"'),
            (f"'{requirement}'", f"'{new}'"),
        ]

        if not any(old in text for old, _ in forms):
            continue

        for old, replacement in forms:
            text = text.replace(old, replacement)

        raised[bump.package] = bump

    lines = text.splitlines(keepends=True)
    inside = False

    for i, line in enumerate(lines):
        section = _SECTION.match(line)

        if section:
            inside = _poetry_section(section.group(1))
            continue

        entry = _POETRY_LINE.match(line.rstrip("\r\n")) if inside else None

        if entry is None:
            continue

        indent, quote, name, equals, value = entry.groups()
        bump = wanted.get(_python_name(name))

        if bump is None or _python_name(name) == "python":
            continue

        new = _raised_poetry_value(value, bump.target)

        if new is None or new == value:
            continue

        ending = line[len(line.rstrip("\r\n")) :]
        lines[i] = f"{indent}{quote}{name}{quote}{equals}{new}{ending}"
        raised[bump.package] = bump

    return "".join(lines), list(raised.values())


def pin_requirements(text: str, bumps: Sequence[Bump]) -> tuple[str, list[Left]]:
    """A requirements file with each `name==version` pin of `bumps` moved to its target; a file pinned with hashes is left as it is."""
    if "--hash" in text:
        return text, [
            Left(b, "the file pins hashes: regenerate it with pip-compile")
            for b in bumps
        ]

    wanted = {_python_name(b.package): b for b in bumps}
    placed: set[str] = set()
    lines = text.splitlines(keepends=True)

    for i, line in enumerate(lines):
        match = _PIN.match(line)
        bump = wanted.get(_python_name(match.group(2))) if match else None

        if match is None or bump is None:
            continue

        lines[i] = line[: match.start(5)] + bump.target + line[match.end(5) :]
        placed.add(bump.package)

    return "".join(lines), [
        Left(b, "no pin for it in the file") for b in bumps if b.package not in placed
    ]


def still_vulnerable(
    lockfile: str, text: str, companion: str | None, bumps: Sequence[Bump]
) -> list[Bump]:
    """The bumps the lockfile does not show yet: a version of the package from the lowest vulnerable one up, still below the target."""
    installed: dict[str, list[str]] = {}

    for pkg in parse(lockfile, text, companion):
        installed.setdefault(pkg.name, []).append(pkg.version)

    return [
        b
        for b in bumps
        if any(
            major_line(v) == b.line
            and compare(v, b.versions[0]) >= 0
            and compare(v, b.target) < 0
            for v in installed.get(b.package, ())
        )
    ]


def scope_by_parent(
    lockfile: str, text: str, companion: str | None, bumps: Sequence[Bump]
) -> tuple[list[Bump], list[Left]]:
    """A package with copies in several major lines gets one override per copy, under the chain of parents that pulls it in; a copy the lockfile gives no distinct chain for is left."""
    split = {b.package for b in bumps if sum(o.package == b.package for o in bumps) > 1}

    if not split:
        return list(bumps), []

    copies: dict[str, list[tuple[str, tuple[str, ...] | None]]] = {}

    for pkg in parse(lockfile, text, companion):
        copies.setdefault(pkg.name, []).append((pkg.version, pkg.path))

    chains: dict[Bump, list[tuple[tuple[str, str], ...]] | None] = {}

    for b in bumps:
        if b.package not in split:
            continue

        found: list[tuple[tuple[str, str], ...]] | None = []

        for version, path in copies.get(b.package, ()):
            if major_line(version) != b.line:
                continue

            if not path or len(path) < 2:
                found = None
                break

            chain = tuple(_name_version(p) for p in path[:-1])
            found = [*found, chain] if found is not None else None

        chains[b] = found or None

    out: list[Bump] = []
    left: list[Left] = []

    for b in bumps:
        if b.package not in split:
            out.append(b)
            continue

        mine = chains[b]
        theirs = {
            c
            for o, found in chains.items()
            if o != b and o.package == b.package and found
            for c in found
        }

        if not mine or theirs & set(mine):
            left.append(
                Left(
                    b,
                    "installed in several major lines and the lockfile does not tell the parents of this copy apart: override it under its parent by hand",
                )
            )
            continue

        out.append(replace(b, parents=tuple(dict.fromkeys(mine))))

    return out, left


def _name_version(label: str) -> tuple[str, str]:
    name, _, version = label.rpartition(" ")

    return (name, version) if name else (label, "")


def _takes(spec: str | None, value: str) -> bool | None:
    parsed = semver(value)

    if spec is None or parsed is None:
        return None

    return admits(spec, parsed)


def _lowest_release(
    known: dict[str, dict[str, str]], installed: str, child: str, target: str
) -> str | None:
    later = [
        v
        for v in known
        if "-" not in v and semver(v) is not None and compare(v, installed) > 0
    ]

    return next(
        (
            v
            for v in sorted(later, key=cmp_to_key(compare))
            if _takes(known[v].get(child), target)
        ),
        None,
    )


def align_parents(
    lockfile: str,
    text: str,
    companion: str | None,
    bumps: Sequence[Bump],
    releases: Releases,
) -> tuple[list[Bump], list[Covered]]:
    """Bumps no parent contradicts. A transitive package whose parent's range excludes its fix moves with that parent: the parent goes to its lowest release whose range takes the fixed version, findings sharing a parent merge into the highest such release, and the child is no longer bumped on its own. A child no parent release takes keeps its own bump, overridden only under the parents that hold it."""
    packages = parse(lockfile, text, companion)
    direct = {p.name for p in packages if p.direct}
    cache: dict[str, dict[str, dict[str, str]] | None] = {}

    def known(name: str) -> dict[str, dict[str, str]] | None:
        if name not in cache:
            cache[name] = releases.dependencies(name)

        return cache[name]

    needs: dict[tuple[str, str], str] = {}
    vulns: dict[tuple[str, str], set[str]] = {}
    pending: list[
        tuple[Bump, list[tuple[tuple[tuple[str, str], ...], str | None, bool]]]
    ] = []
    out: list[Bump] = []

    for b in bumps:
        copies = [
            p
            for p in packages
            if p.name == b.package
            and major_line(p.version) == b.line
            and compare(p.version, b.versions[0]) >= 0
            and compare(p.version, b.target) < 0
        ]
        chains = [
            tuple(_name_version(x) for x in p.path[:-1])
            for p in copies
            if p.path and len(p.path) >= 2
        ]

        if b.direct or b.parents or not copies or len(chains) != len(copies):
            out.append(b)
            continue

        placed: list[tuple[tuple[tuple[str, str], ...], str | None, bool]] = []

        for chain in dict.fromkeys(chains):
            name, installed = chain[-1]
            spec = ((known(name) or {}).get(installed) or {}).get(b.package)
            takes = _takes(spec, b.target)

            if takes is None:
                placed = []
                break

            release = (
                None
                if takes
                else _lowest_release(known(name) or {}, installed, b.package, b.target)
            )
            placed.append((chain, release, takes))

        if all(takes for *_, takes in placed):
            out.append(b)
            continue

        for chain, release, _ in placed:
            if release is not None:
                top = needs.get(chain[-1])
                needs[chain[-1]] = (
                    release if top is None or compare(release, top) > 0 else top
                )
                vulns.setdefault(chain[-1], set()).update(b.vulns)

        pending.append((b, placed))

    for parent, target in needs.items():
        name, installed = parent
        same = next(
            (
                i
                for i, o in enumerate(out)
                if o.package == name and installed in o.versions
            ),
            None,
        )

        if same is None:
            out.append(
                Bump(
                    lockfile=lockfile,
                    ecosystem=bumps[0].ecosystem,
                    package=name,
                    versions=(installed,),
                    target=target,
                    direct=name in direct,
                    vulns=tuple(sorted(vulns[parent])),
                )
            )
            continue

        current = out[same]
        out[same] = replace(
            current,
            target=target if compare(target, current.target) > 0 else current.target,
            vulns=tuple(sorted({*current.vulns, *vulns[parent]})),
        )

    targets = {(o.package, v): o.target for o in out for v in o.versions}
    covered: list[Covered] = []

    for b, placed in pending:
        held = []

        for chain, release, _ in placed:
            name, installed = chain[-1]
            final = targets.get((name, installed), installed)
            spec = ((known(name) or {}).get(final) or {}).get(b.package)
            frees = release is not None and not any(
                _takes(spec, v) for v in b.versions if semver(v) is not None
            )

            if not frees:
                held.append((*chain[:-1], (name, final)))

        if held:
            out.append(replace(b, parents=tuple(held)))
            continue

        covered.append(Covered(b, placed[0][0][-1][0]))

    return out, covered


def _without_paths(line: str, root: Path) -> str:
    bases = (str(root.resolve()), str(root), root.resolve().as_posix(), root.as_posix())

    for base in dict.fromkeys(bases):
        for sep in ("/", "\\"):
            line = line.replace(base + sep, "")

        line = line.replace(base, ".")

    return _WORKER_PATH.sub("<path>", line)


def failure_reason(lines: Sequence[str], root: Path) -> str:
    """What a package manager said when it failed: its error lines (the last lines when none is marked as one), without the pointer to its log file and without the paths of the machine it ran on."""
    said = [
        line.strip() for line in lines if line.strip() and not _LOG_POINTER.search(line)
    ]
    errors = [line for line in said if _ERROR_LINE.search(line)]
    kept = list(dict.fromkeys(_without_paths(x, root) for x in (errors or said)))
    text = "; ".join(kept[-REASON_LINES:])

    return text if len(text) <= REASON_CHARS else "…" + text[-REASON_CHARS + 1 :]


def run_tool(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """`args` in `cwd` with only the environment a package manager needs: no worker secret reaches it."""
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ} | TOOL_ENV

    return subprocess.run(
        resolve(args),
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=TIMEOUT,
        check=False,
    )


class Remedy:
    """Bumps applied to a working copy at `root`: files edited, lockfiles regenerated, the outcome checked against the lockfile itself."""

    def __init__(
        self, root: Path, run: Runner = run_tool, releases: Releases | None = None
    ) -> None:
        self.root = Path(root)
        self.run = run
        self.releases = releases

    def apply(self, bumps: Sequence[Bump]) -> Result:
        result = Result()
        groups: dict[str, list[Bump]] = {}

        for bump in bumps:
            groups.setdefault(bump.lockfile, []).append(bump)

        for lockfile, group in groups.items():
            self._lockfile(lockfile, group, result)

        return result

    def _read(self, relative: str) -> str | None:
        path = self.root / relative

        return path.read_text(encoding="utf-8") if path.is_file() else None

    def _write(self, relative: str, text: str) -> None:
        (self.root / relative).write_text(text, encoding="utf-8")

    def _companion(self, lockfile: str, manager: str) -> str | None:
        name = COMPANIONS.get(manager)

        if name is None:
            return None

        folder = lockfile.rsplit("/", 1)[0] if "/" in lockfile else ""

        return f"{folder}/{name}" if folder else name

    def _lockfile(self, lockfile: str, group: list[Bump], result: Result) -> None:
        manager = manager_of(lockfile)
        lock = self._read(lockfile)

        if manager is None or lock is None:
            result.left += [
                Left(b, f"{lockfile} is not in the repository") for b in group
            ]
            return

        if lockfile.rsplit("/", 1)[-1] in UNSUPPORTED:
            result.left += [
                Left(b, f"{manager} lockfiles are not auto-fixable yet") for b in group
            ]
            return

        companion = self._companion(lockfile, manager)
        manifest = self._read(companion) if companion else None
        covered: list[Covered] = []
        before: dict[str, str | None] = {
            lockfile: lock,
            **({companion: manifest} if companion and manifest is not None else {}),
        }

        if manager == PNPM:
            workspace = self._sibling(lockfile, PNPM_WORKSPACE)
            before[workspace] = self._read(workspace)
        log.info("%s: %s", lockfile, ", ".join(b.label for b in group))

        if manager == REQUIREMENTS:
            text, left = pin_requirements(lock, group)
            self._write(lockfile, text)
            result.left += left
        elif companion is None or manifest is None:
            result.left += [
                Left(b, f"no {COMPANIONS[manager]} next to {lockfile}") for b in group
            ]
            return
        else:
            if manager in NODE:
                group, unscoped = scope_by_parent(lockfile, lock, manifest, group)

                if self.releases is not None:
                    group, covered = align_parents(
                        lockfile, lock, manifest, group, self.releases
                    )
                    log.info("%s: %s", lockfile, ", ".join(b.label for b in group))

                if manager == YARN and is_berry(lock):
                    unscoped += [
                        Left(b, "yarn berry resolutions are not scoped per parent yet")
                        for b in group
                        if b.parents
                    ]
                    group = [b for b in group if not b.parents]

                result.left += unscoped

                if not group:
                    return

            failure, unplaced = self._relock(lockfile, companion, manager, group)

            if failure is not None:
                self._restore(before)
                result.left += [Left(b, failure) for b in group]
                result.left += [Left(c.bump, failure) for c in covered]
                return

            result.left += unplaced

        lock_now = self._read(lockfile) or ""
        manifest_now = self._read(companion) if companion else None
        remaining = set(still_vulnerable(lockfile, lock_now, manifest_now, group))
        failed = {x.bump for x in result.left if x.bump.lockfile == lockfile}

        for bump in group:
            if bump in failed:
                continue

            if bump in remaining:
                result.left.append(
                    Left(bump, f"{manager} kept a version below {bump.target}")
                )
            else:
                result.fixed.append(bump)

        moved = set(
            still_vulnerable(
                lockfile, lock_now, manifest_now, [c.bump for c in covered]
            )
        )
        held = {x.bump.package for x in result.left if x.bump.lockfile == lockfile}

        for c in covered:
            if c.parent in held:
                result.left.append(
                    Left(c.bump, f"its parent {c.parent} was not bumped")
                )
            elif c.bump in moved:
                result.left.append(
                    Left(
                        c.bump,
                        f"{manager} kept a version below {c.bump.target} after bumping {c.parent}",
                    )
                )
            else:
                result.fixed.append(c.bump)

        result.changed += [
            path for path, text in before.items() if self._read(path) != text
        ]

    def _sibling(self, lockfile: str, name: str) -> str:
        folder = lockfile.rsplit("/", 1)[0] if "/" in lockfile else ""

        return f"{folder}/{name}" if folder else name

    def _relock(
        self, lockfile: str, companion: str, manager: str, group: list[Bump]
    ) -> tuple[str | None, list[Left]]:
        """Edit and relock in up to two passes; answers why the package manager failed, if it did, and the bumps no edit could place."""
        folder = self.root / (lockfile.rsplit("/", 1)[0] if "/" in lockfile else "")
        manifest = self._read(companion) or ""
        unplaced: list[Left] = []

        if manager in NODE:
            try:
                manifest, unplaced = raise_node(manifest, manager, group)
            except ValueError:
                return f"{companion} is not valid JSON", []

            self._write(companion, manifest)

        failure = self._lock(folder, manager, group, lockfile)

        if failure:
            return failure, unplaced

        workspace = self._sibling(lockfile, PNPM_WORKSPACE)
        first: dict[str, str | None] = {
            lockfile: self._read(lockfile) or "",
            companion: self._read(companion) or "",
            **({workspace: self._read(workspace)} if manager == PNPM else {}),
        }
        stuck = [
            b
            for b in still_vulnerable(
                lockfile, first[lockfile] or "", first[companion], group
            )
            if b not in {x.bump for x in unplaced}
        ]

        if stuck and manager in NODE:
            manifest, _ = raise_node(first[companion] or "", manager, stuck, True)
            self._write(companion, manifest)

            if manager == PNPM:
                self._write(workspace, pnpm_workspace(first[workspace], stuck))
        elif stuck and manager in PYTHON:
            manifest, raised = raise_pyproject(first[companion] or "", stuck)

            if not raised:
                return None, unplaced

            self._write(companion, manifest)
        else:
            return None, unplaced

        if self._lock(folder, manager, stuck, lockfile):
            self._restore(first)

        return None, unplaced

    def ci_version(self, lockfile: str, manager: str) -> str | None:
        """The version of `manager` the repository's CI installs for the folder of `lockfile`, for npm and pnpm."""
        if manager not in (NPM, PNPM):
            return None

        folder = lockfile.rsplit("/", 1)[0] if "/" in lockfile else ""
        workflows = self.root / WORKFLOWS
        listed = (
            [
                f"{WORKFLOWS}/{p.name}"
                for p in sorted(workflows.iterdir())
                if p.suffix in (".yml", ".yaml")
            ]
            if workflows.is_dir()
            else []
        )
        chains = detect(self._read, listed, [folder])
        tool = chains[0].manager(manager) if chains else None

        version = tool.versions[0] if tool and tool.versions else ""

        return version if version[:1].isdigit() else None

    def _lock(
        self, folder: Path, manager: str, group: Sequence[Bump], lockfile: str
    ) -> str | None:
        command = lock_command(
            manager,
            group,
            self._read(lockfile) or "",
            self.ci_version(lockfile, manager),
        )

        if command is None:
            return None

        log.info("$ %s", " ".join(command))

        try:
            done = self.run(command, folder)
        except FileNotFoundError:
            return f"{command[0]} is not installed where the platform runs it"
        except subprocess.TimeoutExpired:
            return f"{command[0]} did not finish in {TIMEOUT // 60} minutes"

        for line in (done.stdout or "").splitlines()[-40:]:
            emit(line)

        if done.returncode == 0:
            return None

        lines = [
            line
            for line in (done.stderr or done.stdout or "").splitlines()
            if line.strip()
        ]

        for line in lines[-40:]:
            emit(line)

        shown = command[2:] if command[0] == "npx" else command
        why = failure_reason(lines, self.root) or f"exit {done.returncode}"

        return f"{' '.join(shown[:2])} failed: {why}"

    def _restore(self, before: dict[str, str | None]) -> None:
        for path, text in before.items():
            if text is not None:
                self._write(path, text)
            elif (self.root / path).is_file():
                (self.root / path).unlink()

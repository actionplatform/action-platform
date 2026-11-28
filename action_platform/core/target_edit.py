"""Edits to `[deploy]`: add, change and remove a target, moving between the short form (`target = "aws/lambda"`) and `[[deploy.targets]]` without changing what the targets do."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from action_platform.core.exception import ConfigError
from action_platform.core.targets import (
    EMBEDDED_EXECUTORS,
    RESERVED,
    TargetSpec,
    parse_targets,
)


def entry_of(
    name: str,
    kind: str,
    run_by: str = "platform",
    stages: Iterable[str] = (),
    observe: bool | None = None,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A `[[deploy.targets]]` table from a form: defaults and empty values are left out."""
    entry: dict[str, Any] = {"name": name.strip(), "kind": kind.strip()}

    if not entry["kind"]:
        raise ConfigError("a deploy target needs a kind")

    if not entry["name"]:
        entry["name"] = entry["kind"]

    if run_by and run_by != "platform":
        entry["run_by"] = run_by

    stages = [s for s in stages if s]

    if stages:
        entry["stages"] = list(dict.fromkeys(stages))

    if observe is not None:
        entry["observe"] = observe

    for key, value in (options or {}).items():
        if key in RESERVED or value in (None, ""):
            continue

        entry[key] = value

    return entry


def legacy_to_list(deploy: dict, overlaid: Iterable[str] = ()) -> dict:
    """`[deploy] target = "x"` with its options as the first of `[[deploy.targets]]`; the target keeps its name, so its history and its behaviour stay. A short-form target whose kind is in `overlaid` was set up by that overlay, and says so."""
    if not deploy.get("target"):
        return dict(deploy)

    kind = str(deploy["target"])
    options = {k: v for k, v in deploy.items() if k not in RESERVED}
    first = {
        "name": kind,
        "kind": kind,
        **({"overlay": True} if kind in overlaid else {}),
        **options,
    }
    rest = {
        k: v
        for k, v in deploy.items()
        if k in RESERVED and k not in ("target", "targets")
    }

    return {**rest, "targets": [first, *list(deploy.get("targets") or [])]}


def list_to_legacy(deploy: dict) -> dict:
    """The reverse, when what is left is one plain platform target named after its kind."""
    raw = deploy.get("targets") or []

    if deploy.get("target") or len(raw) != 1:
        return dict(deploy)

    only = raw[0]
    options = {k: v for k, v in only.items() if k not in RESERVED}
    plain = set(only) <= {"name", "kind", "overlay", *options}

    if (
        not plain
        or only.get("name", only["kind"]) != only["kind"]
        or only.get("run_by", "platform") != "platform"
    ):
        return dict(deploy)

    rest = {k: v for k, v in deploy.items() if k != "targets"}

    return {**rest, "target": only["kind"], **options}


def put_target(
    deploy: dict,
    entry: dict,
    replacing: str | None = None,
    scopes: Iterable[str] | None = None,
    overlaid: Iterable[str] = (),
) -> dict:
    """`deploy` with `entry` added, or in place of the target named `replacing`; refused when the result is not a valid set of targets."""
    current = legacy_to_list(deploy, overlaid)
    items = list(current.get("targets") or [])

    if replacing is None:
        if any(_name(t) == entry["name"] for t in items):
            raise ConfigError(f"a deploy target named {entry['name']!r} exists")

        items.append(entry)
    else:
        at = next((i for i, t in enumerate(items) if _name(t) == replacing), None)

        if at is None:
            raise ConfigError(_missing(replacing, items))

        old = items[at]

        if old.get("overlay") and old.get("kind") == entry["kind"]:
            entry = {**entry, "overlay": True}

        items[at] = entry

    result = list_to_legacy({**current, "targets": items})
    validate(result, scopes)

    return result


def drop_target(deploy: dict, name: str, overlaid: Iterable[str] = ()) -> dict:
    current = legacy_to_list(deploy, overlaid)
    items = list(current.get("targets") or [])

    if not any(_name(t) == name for t in items):
        raise ConfigError(_missing(name, items))

    items = [t for t in items if _name(t) != name]
    rest = {k: v for k, v in current.items() if k != "targets"}

    return list_to_legacy({**rest, "targets": items} if items else rest)


def validate(deploy: dict, scopes: Iterable[str] | None = None) -> list[TargetSpec]:
    """The targets of `deploy`, or the first reason they cannot work together: unique names, known scopes, a workflow or job for a dispatched run, and no kind run twice by the platform on one scope."""
    specs = parse_targets(deploy)
    known = list(scopes) if scopes is not None else None

    for spec in specs:
        if known is not None:
            for stage in spec.stages:
                if stage not in known:
                    raise ConfigError(
                        f"{spec.name} serves scope {stage!r}, which the app does not have (scopes: {', '.join(known) or 'none'})"
                    )

        if spec.dispatched:
            if not (spec.job if spec.server else spec.workflow):
                what = "a job" if spec.server else "a workflow file"
                raise ConfigError(f"{spec.name} is run by {spec.run_by}: name {what}")

            if spec.run_by not in EMBEDDED_EXECUTORS and not spec.version_parameter:
                raise ConfigError(
                    f"{spec.name}: a {spec.run_by} job takes the release through a parameter; set version_parameter"
                )

    for i, a in enumerate(specs):
        for b in specs[i + 1 :]:
            shared = _shared(a, b, known)

            if a.platform and b.platform and a.kind == b.kind and shared:
                raise ConfigError(
                    f"{a.name} and {b.name} are both run by the platform for {a.kind} and both serve {', '.join(shared)}: a deploy would run it twice; give each its own scopes"
                )

    return specs


def overlaps(specs: list[TargetSpec], scopes: Iterable[str]) -> dict[str, list[str]]:
    """For each scope, the targets that serve it."""
    return {s: [t.name for t in specs if t.serves(s)] for s in scopes}


def _shared(a: TargetSpec, b: TargetSpec, known: list[str] | None) -> list[str]:
    if a.stages and b.stages:
        return sorted(set(a.stages) & set(b.stages))

    if not a.stages and not b.stages:
        return list(known) if known else ["every scope"]

    mine = a.stages or b.stages

    return list(mine)


def _name(raw: dict) -> str:
    return str(raw.get("name") or raw.get("kind") or "")


def _missing(name: str, items: list[dict]) -> str:
    return f"no deploy target named {name!r} (targets: {', '.join(_name(t) for t in items) or 'none'})"


__all__ = [
    "drop_target",
    "entry_of",
    "legacy_to_list",
    "list_to_legacy",
    "overlaps",
    "put_target",
    "validate",
]

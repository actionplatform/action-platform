"""What an OSV record says about one installed package: its severity, its CVSS score, the versions that fix it."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cmp_to_key
from typing import Any

from action_platform.core.vulnerabilities.packages import (
    Package,
    compare,
    osv_name,
)

LEVELS = ("critical", "high", "medium", "low", "unknown")
_DATABASE_LEVELS = {
    "critical": "critical",
    "high": "high",
    "moderate": "medium",
    "medium": "medium",
    "low": "low",
}

_V3 = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
_PR = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}


@dataclass(frozen=True)
class Advisory:
    id: str
    osv_id: str
    aliases: tuple[str, ...]
    summary: str
    severity: str
    score: float | None
    fixed: tuple[str, ...] = ()
    fix: str | None = None
    published: str | None = None
    modified: str | None = None
    references: tuple[str, ...] = field(default_factory=tuple)


def _roundup(value: float) -> float:
    whole = round(value * 100000)

    return (
        whole / 100000.0
        if whole % 10000 == 0
        else (math.floor(whole / 10000) + 1) / 10.0
    )


def cvss3_score(vector: str) -> float | None:
    """The base score of a CVSS 3.x vector; None when it is not one."""
    if not vector.startswith("CVSS:3"):
        return None

    metrics = dict(p.split(":", 1) for p in vector.split("/")[1:] if ":" in p)

    try:
        scope = metrics["S"]
        impact_base = 1 - (
            (1 - _V3["C"][metrics["C"]])
            * (1 - _V3["I"][metrics["I"]])
            * (1 - _V3["A"][metrics["A"]])
        )
        exploitability = (
            8.22
            * _V3["AV"][metrics["AV"]]
            * _V3["AC"][metrics["AC"]]
            * _PR[scope][metrics["PR"]]
            * _V3["UI"][metrics["UI"]]
        )
    except KeyError:
        return None

    if scope == "U":
        impact = 6.42 * impact_base
    else:
        impact = 7.52 * (impact_base - 0.029) - 3.25 * (impact_base - 0.02) ** 15

    if impact <= 0:
        return 0.0

    total = (
        impact + exploitability if scope == "U" else 1.08 * (impact + exploitability)
    )

    return _roundup(min(total, 10))


def level_of(score: float | None) -> str:
    if score is None:
        return "unknown"

    if score >= 9:
        return "critical"

    if score >= 7:
        return "high"

    if score >= 4:
        return "medium"

    return "low" if score > 0 else "unknown"


def _affected(record: dict[str, Any], pkg: Package) -> list[dict[str, Any]]:
    return [
        a
        for a in record.get("affected") or []
        if (a.get("package") or {}).get("ecosystem", "").split(":", 1)[0]
        == pkg.ecosystem
        and osv_name(pkg.ecosystem, (a.get("package") or {}).get("name", ""))
        == pkg.name
    ]


def _score(record: dict[str, Any], affected: list[dict[str, Any]]) -> float | None:
    entries = list(record.get("severity") or [])

    for a in affected:
        entries += list(a.get("severity") or [])

    scores = [
        s
        for e in entries
        if e.get("type") == "CVSS_V3"
        and (s := cvss3_score(str(e.get("score") or ""))) is not None
    ]

    return max(scores) if scores else None


def severity_of(
    record: dict[str, Any], affected: list[dict[str, Any]], score: float | None
) -> str:
    """The database's own rating when it gives one, else the CVSS score's band."""
    candidates = [record.get("database_specific") or {}]
    candidates += [a.get("database_specific") or {} for a in affected]
    candidates += [a.get("ecosystem_specific") or {} for a in affected]

    for data in candidates:
        value = str(data.get("severity") or "").lower()

        if value in _DATABASE_LEVELS:
            return _DATABASE_LEVELS[value]

    return level_of(score)


def fixes(
    affected: list[dict[str, Any]], version: str
) -> tuple[tuple[str, ...], str | None]:
    """Every version a range of the package says fixes it, and the one that fixes `version`: the first fix after it."""
    fixed: set[str] = set()
    fix: str | None = None

    for a in affected:
        for r in a.get("ranges") or []:
            if r.get("type") not in ("ECOSYSTEM", "SEMVER"):
                continue

            introduced: str | None = None

            for event in r.get("events") or []:
                if "introduced" in event:
                    introduced = str(event["introduced"])
                elif "fixed" in event:
                    value = str(event["fixed"])
                    fixed.add(value)
                    inside = (
                        introduced is None
                        or introduced == "0"
                        or compare(version, introduced) >= 0
                    )

                    if (
                        inside
                        and compare(version, value) < 0
                        and (fix is None or compare(value, fix) < 0)
                    ):
                        fix = value

    return tuple(sorted(fixed, key=cmp_to_key(compare))), fix


def display_id(record: dict[str, Any]) -> str:
    """The CVE when the record has one, else its own id: one name for the same flaw across databases."""
    own = str(record.get("id") or "")

    if own.startswith("CVE-"):
        return own

    cve = sorted(a for a in record.get("aliases") or [] if str(a).startswith("CVE-"))

    return cve[0] if cve else own


def advisory(record: dict[str, Any], pkg: Package) -> Advisory:
    affected = _affected(record, pkg)
    score = _score(record, affected)
    fixed, fix = fixes(affected, pkg.version)
    own = str(record.get("id") or "")
    shown = display_id(record)
    aliases = {own, *map(str, record.get("aliases") or [])} - {shown}

    return Advisory(
        id=shown,
        osv_id=own,
        aliases=tuple(sorted(a for a in aliases if a)),
        summary=str(record.get("summary") or record.get("details") or "")[:2000],
        severity=severity_of(record, affected, score),
        score=score,
        fixed=fixed,
        fix=fix,
        published=record.get("published"),
        modified=record.get("modified"),
        references=(
            f"https://osv.dev/vulnerability/{own}",
            *[
                str(r["url"])
                for r in record.get("references") or []
                if r.get("type") in ("ADVISORY", "FIX", "WEB") and r.get("url")
            ][:5],
        ),
    )

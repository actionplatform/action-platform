"""Splits test files into shards balanced by recorded duration, and records those durations from JUnit reports."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

SMOOTHING = 0.5


def weights(files: list[str], durations: dict[str, float]) -> dict[str, float]:
    known = [durations[name] for name in files if durations.get(name, 0) > 0]
    fallback = statistics.median(known) if known else 1.0

    return {
        name: durations[name] if durations.get(name, 0) > 0 else fallback
        for name in files
    }


def plan(
    files: list[str], shards: int, durations: dict[str, float] | None = None
) -> list[list[str]]:
    ordered = sorted(set(files))
    shards = max(1, shards)

    if not durations or not any(durations.get(name, 0) > 0 for name in ordered):
        return [ordered[index::shards] for index in range(shards)]

    weight = weights(ordered, durations)
    loads = [0.0] * shards
    groups: list[list[str]] = [[] for _ in range(shards)]

    for name in sorted(ordered, key=lambda item: (-weight[item], item)):
        target = min(range(shards), key=lambda index: (loads[index], index))
        loads[target] += weight[name]
        groups[target].append(name)

    return [sorted(group) for group in groups]


def module_file(classname: str) -> str | None:
    parts = classname.split(".")

    for position, part in enumerate(parts):
        if part.startswith("test_"):
            return "/".join(parts[: position + 1]) + ".py"

    return None


def junit_durations(report: Path) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)

    for case in ET.parse(report).getroot().iter("testcase"):
        name = case.get("file") or module_file(case.get("classname", ""))

        if name:
            totals[name] += float(case.get("time", 0))

    return dict(totals)


def merge(previous: dict[str, float], measured: dict[str, float]) -> dict[str, float]:
    merged = dict(previous)

    for name, seconds in measured.items():
        if name in previous:
            merged[name] = round(
                SMOOTHING * seconds + (1 - SMOOTHING) * previous[name], 3
            )
        else:
            merged[name] = round(seconds, 3)

    return merged


def load(path: str | None) -> dict[str, float]:
    if not path or not Path(path).is_file():
        return {}

    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan_parser = commands.add_parser("plan")
    plan_parser.add_argument("--index", type=int, required=True)
    plan_parser.add_argument("--shards", type=int, required=True)
    plan_parser.add_argument("--durations")
    plan_parser.add_argument("files", nargs="+")
    record_parser = commands.add_parser("record")
    record_parser.add_argument("--junit", required=True)
    record_parser.add_argument("--durations", required=True)
    args = parser.parse_args(argv)

    if args.command == "plan":
        if not 0 <= args.index < max(1, args.shards):
            parser.error("--index must be between 0 and --shards - 1")

        groups = plan(args.files, args.shards, load(args.durations))

        for name in groups[args.index]:
            print(name)

        return 0

    merged = merge(load(args.durations), junit_durations(Path(args.junit)))
    Path(args.durations).write_text(
        json.dumps(merged, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())

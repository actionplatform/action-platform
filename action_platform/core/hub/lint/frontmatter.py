"""A small reader for the YAML subset a SKILL.md frontmatter uses: scalars, inline and block lists, one level of mapping."""

from __future__ import annotations

import re

KEY = re.compile(r"^([A-Za-z0-9_][\w.-]*)\s*:(?:\s+(.*))?$")


class FrontmatterError(ValueError):
    pass


def split(text: str) -> tuple[str, str]:
    """The frontmatter block and the body of a document."""
    lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")

    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("the file does not start with '---'")

    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1 :])

    raise FrontmatterError("the frontmatter is not closed with '---'")


def parse(block: str) -> dict:
    """The mapping a frontmatter block declares."""
    result: dict = {}
    lines = block.split("\n")
    index = 0

    while index < len(lines):
        line = lines[index]
        index += 1

        if not line.strip():
            continue

        if line[0] in " \t":
            raise FrontmatterError(f"unexpected indentation: {line.strip()!r}")

        match = KEY.match(line.rstrip())

        if not match:
            raise FrontmatterError(f"not a 'key: value' line: {line.strip()!r}")

        key, raw = match.group(1), (match.group(2) or "").strip()

        if key in result:
            raise FrontmatterError(f"duplicate key: {key!r}")

        nested = []

        while index < len(lines) and (
            not lines[index].strip() or lines[index][0] in " \t"
        ):
            nested.append(lines[index])
            index += 1

        result[key] = value(raw, nested)

    return result


def value(raw: str, nested: list[str]):
    body = [line for line in nested if line.strip()]

    if raw in ("|", ">", "|-", ">-"):
        joiner = "\n" if raw.startswith("|") else " "

        return joiner.join(line.strip() for line in body)

    if raw:
        if body:
            raise FrontmatterError(f"unexpected indented lines after {raw!r}")

        return scalar(raw)

    if not body:
        return None

    if all(line.strip().startswith("- ") or line.strip() == "-" for line in body):
        return [scalar(line.strip()[1:].strip()) for line in body]

    mapping = {}

    for line in body:
        match = KEY.match(line.strip())

        if not match:
            raise FrontmatterError(f"not a 'key: value' line: {line.strip()!r}")

        mapping[match.group(1)] = scalar((match.group(2) or "").strip())

    return mapping


def scalar(raw: str):
    if not raw:
        return None

    if raw[0] in "\"'":
        if len(raw) < 2 or raw[-1] != raw[0]:
            raise FrontmatterError(f"unterminated quoted value: {raw!r}")

        return raw[1:-1]

    if raw[0] == "[":
        if raw[-1] != "]":
            raise FrontmatterError(f"unterminated list: {raw!r}")

        inner = raw[1:-1].strip()

        return [scalar(part.strip()) for part in inner.split(",")] if inner else []

    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"

    return raw

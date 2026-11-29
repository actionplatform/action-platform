#!/usr/bin/env python3
"""Check that every `action-platform-api` command a compose file runs on an image parses on that image."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

PROGRAM = "action-platform-api"
SERVICE = re.compile(r"^  ([A-Za-z0-9_.-]+):\s*$")
ARRAY = re.compile(r"^\s+(?:command|test):\s*(\[.*\])\s*$")
DEFAULT = re.compile(r"\$\{[A-Za-z0-9_]+:-([^}]*)\}")


def commands(compose: str, image_var: str) -> list[tuple[str, list[str]]]:
    found: list[tuple[str, list[str]]] = []
    service, image = "", ""
    lines: list[str] = []

    def flush() -> None:
        if service and f"${{{image_var}" in image:
            for line in lines:
                match = ARRAY.match(line)

                if not match:
                    continue

                argv = [DEFAULT.sub(r"\1", str(a)) for a in json.loads(match.group(1))]

                if argv[:1] == ["CMD"]:
                    argv = argv[1:]

                if argv[:1] == [PROGRAM]:
                    found.append((service, argv))

    for line in compose.splitlines():
        match = SERVICE.match(line)

        if match or (line and not line.startswith(" ")):
            flush()
            service, image, lines = (match.group(1) if match else ""), "", []
        elif service:
            lines.append(line)

            if line.strip().startswith("image:"):
                image = line

    flush()

    return found


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print("usage: compose_commands.py IMAGE_VAR IMAGE COMPOSE...", file=sys.stderr)

        return 2

    image_var, image, files = argv[0], argv[1], argv[2:]
    failed = 0

    for path in files:
        for service, args in commands(
            Path(path).read_text(encoding="utf-8"), image_var
        ):
            run = subprocess.run(
                ["docker", "run", "--rm", image, *args, "--help"],
                capture_output=True,
                text=True,
            )
            status = "ok" if run.returncode == 0 else "FAILED"
            print(f"{status}: {path} {service}: {' '.join(args)}")

            if run.returncode != 0:
                failed += 1
                print(run.stderr.strip() or run.stdout.strip(), file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

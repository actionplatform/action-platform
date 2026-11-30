#!/usr/bin/env python3
"""Check that every `action-platform-api` command a compose file runs on an image parses on that image, or on the code checked out here."""

from __future__ import annotations

import argparse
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


def parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "image_var", help="the variable naming the image, e.g. AP_IMAGE_WORKER"
    )
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--image", help="run the commands in this image with docker")
    where.add_argument(
        "--local",
        action="store_true",
        help=f"run the commands with the {PROGRAM} installed here",
    )
    parser.add_argument("files", nargs="+", metavar="COMPOSE")

    return parser.parse_args(argv)


def runner(image: str | None) -> list[str]:
    return ["docker", "run", "--rm", image] if image else []


def main(argv: list[str]) -> int:
    args = parse(argv)
    prefix = runner(args.image)
    failed = 0

    for path in args.files:
        for service, command in commands(
            Path(path).read_text(encoding="utf-8"), args.image_var
        ):
            run = subprocess.run(
                [*prefix, *command, "--help"],
                capture_output=True,
                text=True,
            )
            status = "ok" if run.returncode == 0 else "FAILED"
            print(f"{status}: {path} {service}: {' '.join(command)}")

            if run.returncode != 0:
                failed += 1
                print(run.stderr.strip() or run.stdout.strip(), file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

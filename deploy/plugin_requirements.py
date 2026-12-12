"""Keep, in an exported requirements file, only the bundled plugins an image asks for."""

import re
import sys
from pathlib import Path

PLUGIN = re.compile(r"^(apx[-_][A-Za-z0-9_.-]*?)\s*(?:==|;|\\|$)")


def wanted(spec: str) -> set[str]:
    return {
        name.strip().lower().replace("_", "-")
        for name in re.split(r"[,\s]+", spec)
        if name.strip()
    }


def entries(text: str) -> list[list[str]]:
    groups: list[list[str]] = []
    joined = False

    for line in text.splitlines():
        if joined:
            groups[-1].append(line)
        else:
            groups.append([line])

        joined = line.rstrip().endswith("\\")

    return groups


def keep(text: str, names: set[str]) -> str:
    kept = []

    for group in entries(text):
        found = PLUGIN.match(group[0])

        if found and found.group(1).lower().replace("_", "-") not in names:
            continue

        kept.extend(group)

    return "\n".join(kept) + "\n"


def main(spec: str, source: str, target: str) -> int:
    text = Path(source).read_text(encoding="utf-8")
    Path(target).write_text(keep(text, wanted(spec)), encoding="utf-8")

    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

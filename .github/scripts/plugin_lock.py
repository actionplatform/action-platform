import json
import re
import sys
import urllib.request

import tomllib

INDEX = "https://raw.githubusercontent.com/actionplatform/plugins-index/main/index.json"


def parts(version):
    return tuple(int(n) for n in re.findall(r"\d+", version.split("-")[0]))


def behind(locked, published):
    return [
        f"{name} {have} is locked, the index has {published[name]}"
        for name, have in sorted(locked.items())
        if name in published and parts(published[name]) > parts(have)
    ]


def newest(plugins):
    found = {}

    for plugin in plugins:
        name, latest = plugin.get("pypi"), plugin.get("latest") or ""

        if not name:
            continue

        if name not in found or parts(latest) > parts(found[name]):
            found[name] = latest

    return found


def main(lock="apps/api/poetry.lock"):
    with open(lock, "rb") as f:
        packages = tomllib.load(f)["package"]

    locked = {p["name"]: p["version"] for p in packages if p["name"].startswith("apx-")}

    with urllib.request.urlopen(INDEX, timeout=20) as r:
        plugins = json.load(r)["plugins"]

    late = behind(locked, newest(plugins))

    for line in late:
        print(f"::error::{line}")

    return 1 if late else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))

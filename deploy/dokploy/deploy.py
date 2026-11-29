#!/usr/bin/env python3
"""Deploy a Dokploy compose service with the compose of the api release it runs."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "actionplatform/action-platform"
ASSET = "docker-compose.dokploy.yml"
IMAGES = {
    "AP_IMAGE_API": "api",
    "AP_IMAGE_WORKER": "api",
    "AP_IMAGE_WEB": "web",
}
DEFAULT_IMAGE = "actionplatformio/action-platform-{name}"
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
SERVICE = re.compile(r"^  ([A-Za-z0-9_.-]+):\s*$")


class DeployError(Exception):
    pass


def read_env(text: str) -> dict[str, str]:
    values = {}

    for line in text.splitlines():
        match = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", line)

        if match:
            values[match.group(1)] = match.group(2).strip().strip("\"'")

    return values


def tag_of(image: str) -> str:
    return image.rsplit(":", 1)[1] if ":" in image.rsplit("/", 1)[-1] else ""


def repository_of(image: str, name: str) -> str:
    if image and ":" in image.rsplit("/", 1)[-1]:
        return image.rsplit(":", 1)[0]

    return image or DEFAULT_IMAGE.format(name=name)


def pin(env: str, versions: dict[str, str]) -> str:
    current = read_env(env)
    wanted = {
        key: f"{repository_of(current.get(key, ''), key[len('AP_IMAGE_') :].lower())}:{versions[component]}"
        for key, component in IMAGES.items()
    }
    lines, seen = [], set()

    for line in env.splitlines():
        key = line.split("=", 1)[0].strip()

        if key in wanted:
            lines.append(f"{key}={wanted[key]}")
            seen.add(key)
        else:
            lines.append(line)

    lines += [f"{key}={value}" for key, value in wanted.items() if key not in seen]

    return "\n".join(lines) + "\n"


def services(compose: str) -> list[str]:
    names, inside = [], False

    for line in compose.splitlines():
        if line.startswith("services:"):
            inside = True
        elif line and not line.startswith(" ") and not line.startswith("#"):
            inside = False
        elif inside and SERVICE.match(line):
            names.append(SERVICE.match(line).group(1))

    return names


def versions_for(env: str, api: str | None, web: str | None) -> dict[str, str]:
    current = read_env(env)
    chosen = {
        "api": api or tag_of(current.get("AP_IMAGE_API", "")),
        "web": web or tag_of(current.get("AP_IMAGE_WEB", "")),
    }

    for component, version in chosen.items():
        if not VERSION.match(version):
            raise DeployError(
                f"{component}: no version to deploy (got {version!r}); pass --{component} X.Y.Z"
            )

    return chosen


def plan(current: dict, compose: str, versions: dict[str, str]) -> dict:
    env = current.get("env") or ""
    new_env = pin(env, versions)
    names = services(compose)
    missing = sorted(
        {d["serviceName"] for d in current.get("domains") or () if d.get("serviceName")}
        - set(names)
    )
    raw = current.get("sourceType") == "raw"
    before = services(current.get("composeFile") or "") if raw else []

    return {
        "update": {
            "composeId": current["composeId"],
            "sourceType": "raw",
            "composeFile": compose,
            "env": new_env,
            "autoDeploy": False,
        },
        "source": (
            "raw"
            if raw
            else f"{current.get('sourceType')} {current.get('customGitUrl') or current.get('repository')}"
            f"@{current.get('customGitBranch') or current.get('branch')}:{current.get('composePath')}"
        ),
        "images": {
            key: (read_env(env).get(key, ""), read_env(new_env)[key]) for key in IMAGES
        },
        "diff": (
            list(
                difflib.unified_diff(
                    (current.get("composeFile") or "").splitlines(),
                    compose.splitlines(),
                    "deployed",
                    f"api/v{versions['api']}",
                    lineterm="",
                )
            )
            if raw
            else []
        ),
        "added": [n for n in names if n not in before] if raw else [],
        "removed": [n for n in before if n not in names],
        "missing_domains": missing,
    }


def report(steps: dict, versions: dict[str, str], out) -> None:
    print(
        f"compose: {steps['source']} → raw {ASSET} of api/v{versions['api']}, auto deploy off",
        file=out,
    )

    for key, (old, new) in steps["images"].items():
        print(f"{key}: {old or '(unset)'} → {new}", file=out)

    if steps["added"] or steps["removed"]:
        print(
            f"services added: {', '.join(steps['added']) or '-'}; removed: {', '.join(steps['removed']) or '-'}"
            + ("; --apply needs --stop-first" if steps["removed"] else ""),
            file=out,
        )

    for line in steps["diff"]:
        print(line, file=out)

    for name in steps["missing_domains"]:
        print(
            f"a domain routes to {name!r}, which this compose does not define: point it at the new service first",
            file=out,
        )


class Dokploy:
    def __init__(self, host: str, key: str) -> None:
        self.base = f"https://{host}/api"
        self.key = key

    def call(self, route: str, body: dict | None = None):
        url = f"{self.base}/{route}"
        data = None
        headers = {"x-api-key": self.key, "accept": "application/json"}

        if body is not None:
            data = json.dumps(body).encode()
            headers["content-type"] = "application/json"

        request = urllib.request.Request(url, data=data, headers=headers)

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                text = response.read().decode()
        except urllib.error.HTTPError as e:
            raise DeployError(
                f"{route}: HTTP {e.code} {e.read().decode()[:300]}"
            ) from e

        return json.loads(text) if text else None


def fetch_compose(repo: str, api: str) -> str:
    url = f"https://github.com/{repo}/releases/download/api/v{api}/{ASSET}"

    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read().decode()
    except urllib.error.HTTPError as e:
        raise DeployError(
            f"api/v{api} has no {ASSET} (HTTP {e.code}): its image workflow has not attached it,"
            " or the compose check failed"
        ) from e


def api_key(name: str, env_file: str | None) -> str:
    if os.environ.get(name):
        return os.environ[name]

    if env_file and Path(env_file).expanduser().is_file():
        value = read_env(Path(env_file).expanduser().read_text(encoding="utf-8")).get(
            name
        )

        if value:
            return value

    raise DeployError(f"{name} is not set")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host", required=True, help="Dokploy panel host, e.g. dokploy.example.com"
    )
    parser.add_argument("--compose-id", required=True)
    parser.add_argument(
        "--key-env", default="DOKPLOY_API_KEY", help="variable holding the API key"
    )
    parser.add_argument(
        "--env-file",
        default="~/.env",
        help="read the key from here when the variable is unset",
    )
    parser.add_argument("--api", help="api/worker version; default the one pinned now")
    parser.add_argument("--web", help="web version; default the one pinned now")
    parser.add_argument("--repo", default=REPO)
    parser.add_argument(
        "--stop-first",
        action="store_true",
        help="stop the running services before the update; required when the compose renames or drops services",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="update and deploy; without it, only show the plan",
    )
    args = parser.parse_args(argv)

    try:
        dokploy = Dokploy(args.host, api_key(args.key_env, args.env_file))
        current = dokploy.call(f"compose.one?composeId={args.compose_id}")
        versions = versions_for(current.get("env") or "", args.api, args.web)
        steps = plan(current, fetch_compose(args.repo, versions["api"]), versions)
        report(steps, versions, sys.stdout)

        if steps["missing_domains"]:
            return 1

        if not args.apply:
            print("dry run: --apply updates the service and deploys it")

            return 0

        if steps["removed"] and not args.stop_first:
            print(
                "services would be renamed or dropped while the old ones keep running on the same volumes:"
                " pass --stop-first",
                file=sys.stderr,
            )

            return 1

        if args.stop_first:
            dokploy.call("compose.stop", {"composeId": args.compose_id})

        dokploy.call("compose.update", steps["update"])
        dokploy.call("compose.deploy", {"composeId": args.compose_id})
        print(f"deploy queued: api {versions['api']}, web {versions['web']}")

        return 0
    except DeployError as e:
        print(f"error: {e}", file=sys.stderr)

        return 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Deploy a Dokploy compose service with the compose of the api release it runs."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

REPO = "actionplatform/action-platform"
ASSET = "docker-compose.dokploy.yml"
IMAGES = {
    "AP_IMAGE_API": "api",
    "AP_IMAGE_WORKER": "api",
    "AP_IMAGE_WEB": "web",
}
DEFAULT_IMAGE = "actionplatformio/action-platform-{name}"
CORE = "-core"
VERSION = re.compile(r"^\d+\.\d+\.\d+(-core)?$")
SERVICE = re.compile(r"^  ([A-Za-z0-9_.-]+):\s*$")
GITHUB_URL = re.compile(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$")
REF_FIELDS = {"git": "customGitBranch", "github": "branch"}
FINISHED = {"done", "error"}
POLL_SECONDS = 10


class DeployError(Exception):
    pass


@dataclass(frozen=True)
class Source:
    kind: str
    repo: str = ""
    ref: str = ""
    path: str = ""

    @property
    def tracked(self) -> bool:
        return self.kind in REF_FIELDS

    def describe(self, ref: str | None = None) -> str:
        if not self.tracked:
            return self.kind

        return f"{self.kind} {self.repo}@{ref or self.ref}:{self.path}"


@dataclass(frozen=True)
class Composes:
    deployed: str
    target: str


def release_tag(api: str) -> str:
    return f"api/v{api.removesuffix(CORE)}"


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
        match = SERVICE.match(line)

        if line.startswith("services:"):
            inside = True
        elif line and not line.startswith(" ") and not line.startswith("#"):
            inside = False
        elif inside and match:
            names.append(match.group(1))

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


def repo_of_url(url: str) -> str:
    match = GITHUB_URL.search(url.strip())

    return match.group(1) if match else url


def source_of(current: dict[str, Any]) -> Source:
    kind = current.get("sourceType") or ""

    if kind == "raw":
        return Source(kind)

    if kind == "git":
        repo = repo_of_url(current.get("customGitUrl") or "")
    elif kind == "github":
        repo = f"{current.get('owner')}/{current.get('repository')}"
    else:
        raise DeployError(
            f"source {kind!r} is not supported: the service needs a git, github or raw compose"
        )

    return Source(
        kind,
        repo,
        current.get(REF_FIELDS[kind]) or "",
        (current.get("composePath") or "").removeprefix("./"),
    )


def check_repo(source: Source, repo: str) -> None:
    if source.tracked and source.repo.lower() != repo.lower():
        raise DeployError(
            f"the service builds from {source.repo}, not {repo}: pass --repo or fix its git source"
        )


def update_for(
    current: dict[str, Any], source: Source, compose: str, env: str, api: str
) -> dict[str, Any]:
    update: dict[str, Any] = {
        "composeId": current["composeId"],
        "env": env,
        "autoDeploy": False,
    }

    if source.tracked:
        update[REF_FIELDS[source.kind]] = release_tag(api)
    else:
        update |= {"sourceType": "raw", "composeFile": compose}

    return update


def target_of(source: Source, api: str) -> str:
    if source.tracked:
        return source.describe(release_tag(api))

    return f"raw {ASSET} of {release_tag(api)}"


def plan(
    current: dict[str, Any],
    source: Source,
    composes: Composes,
    versions: dict[str, str],
) -> dict[str, Any]:
    env = current.get("env") or ""
    new_env = pin(env, versions)
    names = services(composes.target)
    before = services(composes.deployed)
    routed = {
        d["serviceName"] for d in current.get("domains") or () if d.get("serviceName")
    }

    return {
        "update": update_for(
            current, source, composes.target, new_env, versions["api"]
        ),
        "source": source.describe(),
        "target": target_of(source, versions["api"]),
        "images": {
            key: (read_env(env).get(key, ""), read_env(new_env)[key]) for key in IMAGES
        },
        "diff": list(
            difflib.unified_diff(
                composes.deployed.splitlines(),
                composes.target.splitlines(),
                "deployed",
                release_tag(versions["api"]),
                lineterm="",
            )
        ),
        "added": [n for n in names if n not in before],
        "removed": [n for n in before if n not in names],
        "missing_domains": sorted(routed - set(names)),
    }


def report(steps: dict[str, Any], out: TextIO) -> None:
    print(f"compose: {steps['source']} → {steps['target']}, auto deploy off", file=out)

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

    def call(self, route: str, body: dict[str, Any] | None = None) -> Any:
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


def fetch(url: str, missing: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            text: str = response.read().decode()
    except urllib.error.HTTPError as e:
        raise DeployError(f"{missing} (HTTP {e.code})") from e

    return text


def fetch_compose(repo: str, api: str) -> str:
    tag = release_tag(api)

    return fetch(
        f"https://github.com/{repo}/releases/download/{tag}/{ASSET}",
        f"{tag} has no {ASSET}: its image workflow has not attached it, or the compose check failed",
    )


def fetch_tracked(source: Source, ref: str) -> str:
    return fetch(
        f"https://raw.githubusercontent.com/{source.repo}/{ref}/{source.path}",
        f"{source.repo} has no {source.path} at {ref}",
    )


def composes_for(
    current: dict[str, Any], source: Source, repo: str, api: str
) -> Composes:
    released = fetch_compose(repo, api)

    if not source.tracked:
        return Composes(current.get("composeFile") or "", released)

    return Composes(
        fetch_tracked(source, source.ref), fetch_tracked(source, release_tag(api))
    )


def deployment_ids(current: dict[str, Any]) -> set[str]:
    return {d["deploymentId"] for d in current.get("deployments") or ()}


def newest(deployments: list[dict[str, Any]], known: set[str]) -> dict[str, Any] | None:
    new = [d for d in deployments if d["deploymentId"] not in known]

    return max(new, key=lambda d: d.get("createdAt") or "") if new else None


def follow(
    dokploy: Dokploy, compose_id: str, known: set[str], timeout: float
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        current = dokploy.call(f"compose.one?composeId={compose_id}")
        deployment = newest(current.get("deployments") or [], known)

        if deployment and deployment.get("status") in FINISHED:
            return deployment

    raise DeployError(
        f"the deploy did not finish in {timeout:.0f}s: check the deployment in Dokploy"
    )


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


def parse(argv: list[str] | None) -> argparse.Namespace:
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
        "--timeout",
        type=float,
        default=900,
        help="seconds to wait for the deploy to finish",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="update and deploy; without it, only show the plan",
    )

    return parser.parse_args(argv)


def apply(
    dokploy: Dokploy,
    args: argparse.Namespace,
    current: dict[str, Any],
    steps: dict[str, Any],
) -> dict[str, Any]:
    if args.stop_first:
        dokploy.call("compose.stop", {"composeId": args.compose_id})

    dokploy.call("compose.update", steps["update"])
    dokploy.call("compose.deploy", {"composeId": args.compose_id})
    print("deploy queued, waiting for it to finish")

    return follow(dokploy, args.compose_id, deployment_ids(current), args.timeout)


def run(args: argparse.Namespace) -> int:
    dokploy = Dokploy(args.host, api_key(args.key_env, args.env_file))
    current = dokploy.call(f"compose.one?composeId={args.compose_id}")
    source = source_of(current)
    check_repo(source, args.repo)
    versions = versions_for(current.get("env") or "", args.api, args.web)
    steps = plan(
        current,
        source,
        composes_for(current, source, args.repo, versions["api"]),
        versions,
    )
    report(steps, sys.stdout)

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

    deployment = apply(dokploy, args, current, steps)

    if deployment.get("status") != "done":
        print(
            f"deploy failed: {deployment.get('errorMessage') or 'no error message'};"
            f" log {deployment.get('logPath')}",
            file=sys.stderr,
        )

        return 1

    print(f"deployed: api {versions['api']}, web {versions['web']}")

    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return run(parse(argv))
    except DeployError as e:
        print(f"error: {e}", file=sys.stderr)

        return 1


if __name__ == "__main__":
    sys.exit(main())
